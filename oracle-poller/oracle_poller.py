#!/usr/bin/env python3
"""
Oracle Cloud Always Free A1 capacity poller for Sam (KF0RIZ).

Tries to launch the agreed instance ("Oracle-vm", VM.Standard.A1.Flex,
Canonical Ubuntu 24.04 aarch64) in us-chicago-1, rotating across the three
availability domains and a size ladder that favors 2 OCPUs / 12 GB, until
Oracle has capacity. Runs unattended under systemd on the tower.

Safety rails:
- Checks whether "Oracle-vm" already exists before launching (startup and
  every rotation cycle) and stops if it does. Never creates a duplicate.
- Only retries on out-of-capacity / throttling / transient errors. Stops on
  auth or configuration errors so a broken setup fails loudly in the log
  instead of looping forever. (Auth errors retry for the first 15 minutes,
  because a brand-new API key can take a short while to activate.)
- Polite interval (default 60 s + jitter) with longer backoff when Oracle
  throttles. This is a patient poller, not a hammer.
- Self-stops at a deadline (default 2026-12-24 23:59 local) so the API key
  does not sit armed forever. Extend ORACLE_POLLER_DEADLINE to keep going.
- Free Tier only: the shape is hard-coded to the Always Free-eligible
  VM.Standard.A1.Flex and sizes stay inside the 2 OCPU / 12 GB allowance.

Credentials come from ~/.oci/config (standard OCI SDK config). The private
API key never leaves the tower and is never logged.

Optional Telegram ping: put TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in
telegram.env next to this script (chmod 600). Sam gets a message when the
poller arms, when the VM lands, and if it stops on a fatal error or the
deadline. Notification is best-effort and never blocks polling.

Usage:
    oracle_poller.py --check   # validate config + discovery, launch nothing
    oracle_poller.py           # poll until success, deadline, or fatal error
"""

import argparse
import logging
import os
import random
import signal
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

import oci

# ---------------------------------------------------------------------------
# Fixed recipe (agreed with Sam; do not widen without asking him)
# ---------------------------------------------------------------------------
DISPLAY_NAME = "Oracle-vm"
SHAPE = "VM.Standard.A1.Flex"  # Always Free-eligible
EXPECTED_REGION = "us-chicago-1"
VCN_NAME = "vcn-20261209-1041"
SUBNET_NAME = "subnet-20261209-1041"
SSH_PUBLIC_KEY = (
    "ssh-ed25519 AAAAC3NzaC1lZDIINTE5AAAAIJ6QTdnTB/Z7rqnESKjUGvOw3j1/"
    "qV+AHklA9nsNpImq tower-to-oracle-vm"
)

INTERVAL_SECONDS = int(os.environ.get("ORACLE_POLLER_INTERVAL", "60"))
THROTTLE_BACKOFF_SECONDS = int(os.environ.get("ORACLE_POLLER_THROTTLE_BACKOFF", "300"))
DEADLINE_TEXT = os.environ.get("ORACLE_POLLER_DEADLINE", "2026-12-24T23:59:59")
AUTH_GRACE_SECONDS = 900  # new API keys can take a bit to activate

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "poller.log"
SUCCESS_FILE = BASE_DIR / "SUCCESS.txt"

log = logging.getLogger("oracle-poller")
_stop = False


def _handle_signal(signum, _frame):
    global _stop
    log.info("Received signal %s; stopping after current step.", signum)
    _stop = True


def setup_logging():
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s",
                            datefmt="%Y-%m-%d %H:%M:%S")
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(fmt)
    log.addHandler(stream)
    try:
        file_handler = RotatingFileHandler(
            LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3)
        file_handler.setFormatter(fmt)
        log.addHandler(file_handler)
    except OSError as exc:  # journal still gets everything
        log.warning("Could not open log file %s: %s", LOG_FILE, exc)


# ---------------------------------------------------------------------------
# Telegram notification (optional, best-effort)
# ---------------------------------------------------------------------------
def _telegram_settings():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if token and chat_id:
        return token, chat_id
    env_file = BASE_DIR / "telegram.env"
    try:
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip("'\"")
            if key == "TELEGRAM_BOT_TOKEN" and not token:
                token = value
            elif key == "TELEGRAM_CHAT_ID" and not chat_id:
                chat_id = value
    except OSError:
        pass
    return token, chat_id


def telegram_notify(text):
    """Send a Telegram message if configured. Never raises."""
    token, chat_id = _telegram_settings()
    if not token or not chat_id:
        return False
    try:
        data = urllib.parse.urlencode(
            {"chat_id": chat_id, "text": text[:3500]}).encode()
        request = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage", data=data)
        with urllib.request.urlopen(request, timeout=15) as response:
            ok = response.status == 200
        log.info("Telegram notification %s.", "sent" if ok else "failed")
        return ok
    except Exception as exc:  # noqa: BLE001 - notification must not kill polling
        log.warning("Telegram notification failed: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Rotation: mostly the size Sam wants (2/12), smaller sizes sprinkled in
# because fragmented free capacity sometimes fits 1/12 or 1/6 first.
# Each entry is (ocpus, memory_gb, ad_index or None for rotating AD).
# ---------------------------------------------------------------------------
def build_rotation(num_ads):
    rotation = []
    for _ in range(2):
        for ad in range(num_ads):
            rotation.append((2, 12, ad))
    rotation.append((1, 12, None))
    for ad in range(num_ads):
        rotation.append((2, 12, ad))
    rotation.append((1, 6, None))
    return rotation


def classify_error(exc):
    """Bucket an OCI ServiceError: capacity/throttle/limit/auth/config/transient."""
    status = getattr(exc, "status", None)
    code = (getattr(exc, "code", "") or "")
    message = (getattr(exc, "message", "") or str(exc)).lower()
    if status == 429 or code == "TooManyRequests" or "too many requests" in message:
        return "throttle"
    if "capacity" in message:
        return "capacity"
    if code == "LimitExceeded" or "limit" in message and status == 400:
        return "limit"
    if status in (401, 403) or code in ("NotAuthenticated", "NotAuthorizedOrNotFound"):
        return "auth"
    if status == 400:
        return "config"
    return "transient"


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------
def discover(config):
    tenancy = config["tenancy"]
    identity = oci.identity.IdentityClient(config)
    compute = oci.core.ComputeClient(config)
    network = oci.core.VirtualNetworkClient(config)

    ads = sorted(
        ad.name for ad in
        identity.list_availability_domains(compartment_id=tenancy).data)
    if not ads:
        raise RuntimeError("No availability domains returned for tenancy.")
    log.info("Availability domains: %s", ", ".join(ads))

    vcns = {v.id: v.display_name
            for v in network.list_vcns(compartment_id=tenancy).data}
    subnet = None
    for candidate in network.list_subnets(compartment_id=tenancy).data:
        if candidate.display_name != SUBNET_NAME:
            continue
        if vcns.get(candidate.vcn_id) == VCN_NAME:
            subnet = candidate
            break
        subnet = subnet or candidate  # name match even if VCN name differs
    if subnet is None:
        raise RuntimeError(
            f"Subnet {SUBNET_NAME!r} not found in root compartment. "
            "Refusing to create networking; check the console.")
    log.info("Subnet: %s (%s) in VCN %s",
             subnet.display_name, subnet.id, vcns.get(subnet.vcn_id, "?"))

    image = pick_image(compute, tenancy)
    log.info("Image: %s (%s)", image.display_name, image.id)
    return compute, network, ads, subnet, image


def pick_image(compute, compartment_id):
    def usable(img):
        name = img.display_name or ""
        return ("24.04" in name and "aarch64" in name
                and "Minimal" not in name and "GPU" not in name)

    response = compute.list_images(
        compartment_id=compartment_id,
        operating_system="Canonical Ubuntu",
        operating_system_version="24.04",
        shape=SHAPE,
        sort_by="TIMECREATED",
        sort_order="DESC",
    )
    for img in response.data:
        if usable(img):
            return img
    # Fallback: unfiltered by version, match on the display name.
    response = compute.list_images(
        compartment_id=compartment_id,
        operating_system="Canonical Ubuntu",
        shape=SHAPE,
        sort_by="TIMECREATED",
        sort_order="DESC",
    )
    for img in response.data:
        if usable(img):
            return img
    raise RuntimeError(
        "No Canonical Ubuntu 24.04 aarch64 (non-Minimal) image found for "
        f"{SHAPE}. Refusing to guess an image.")


def existing_instance(compute, compartment_id):
    for inst in compute.list_instances(compartment_id=compartment_id).data:
        if (inst.display_name == DISPLAY_NAME
                and inst.lifecycle_state != "TERMINATED"):
            return inst
    return None


def build_launch_details(compartment_id, ad_name, ocpus, memory_gb,
                         subnet_id, image_id):
    return oci.core.models.LaunchInstanceDetails(
        compartment_id=compartment_id,
        display_name=DISPLAY_NAME,
        availability_domain=ad_name,
        shape=SHAPE,
        shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
            ocpus=ocpus,
            memory_in_gbs=memory_gb,
        ),
        source_details=oci.core.models.InstanceSourceViaImageDetails(
            source_type="image",
            image_id=image_id,
            # No boot_volume_size_in_gbs: use the image default (~46.6 GB),
            # matching the console recipe and the Always Free allowance.
        ),
        create_vnic_details=oci.core.models.CreateVnicDetails(
            subnet_id=subnet_id,
            assign_public_ip=True,
            assign_ipv6_ip=False,
            assign_private_dns_record=True,
        ),
        metadata={"ssh_authorized_keys": SSH_PUBLIC_KEY},
        is_pv_encryption_in_transit_enabled=True,
    )


def record_success(lines):
    text = "\n".join(lines) + "\n"
    log.info("SUCCESS:\n%s", text)
    try:
        SUCCESS_FILE.write_text(text)
    except OSError as exc:
        log.warning("Could not write %s: %s", SUCCESS_FILE, exc)
    telegram_notify("Oracle VM landed!\n" + text)


def describe_existing(inst):
    shape_config = getattr(inst, "shape_config", None)
    size = ""
    if shape_config is not None:
        size = (f", {shape_config.ocpus} OCPUs / "
                f"{shape_config.memory_in_gbs} GB")
    return [
        f"{DISPLAY_NAME} already exists; not creating a duplicate.",
        f"Instance OCID: {inst.id}",
        f"State: {inst.lifecycle_state}",
        f"Availability domain: {inst.availability_domain}",
        f"Shape: {inst.shape}{size}",
        f"Recorded: {datetime.now().isoformat(timespec='seconds')}",
    ]


def fetch_public_ip(compute, network, compartment_id, instance_id):
    """Best-effort: the VNIC/IP may take a few seconds to appear."""
    for _ in range(6):
        try:
            attachments = compute.list_vnic_attachments(
                compartment_id=compartment_id,
                instance_id=instance_id).data
            for attachment in attachments:
                if attachment.lifecycle_state != "ATTACHED":
                    continue
                vnic = network.get_vnic(attachment.vnic_id).data
                if vnic.public_ip:
                    return vnic.public_ip, vnic.private_ip
        except Exception as exc:  # noqa: BLE001 - best effort only
            log.info("Public IP lookup not ready yet: %s", exc)
        time.sleep(10)
    return None, None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="validate config and discovery; launch nothing")
    args = parser.parse_args()

    setup_logging()
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    try:
        deadline = datetime.fromisoformat(DEADLINE_TEXT)
    except ValueError:
        log.error("Bad ORACLE_POLLER_DEADLINE %r; want e.g. 2026-12-24T23:59:59",
                  DEADLINE_TEXT)
        return 2

    try:
        config = oci.config.from_file()
        oci.config.validate_config(config)
    except Exception as exc:  # noqa: BLE001
        log.error("Could not load ~/.oci/config: %s", exc)
        log.error("Create the API key in the console and write the config "
                  "snippet to ~/.oci/config first (see README).")
        return 2

    region = config.get("region", "")
    if region != EXPECTED_REGION:
        log.warning("Config region is %r, expected %r. Always Free capacity "
                    "only exists in the home region; continuing anyway.",
                    region, EXPECTED_REGION)

    compartment_id = config["tenancy"]  # root compartment
    started = time.monotonic()

    try:
        compute, network, ads, subnet, image = discover(config)
        existing = existing_instance(compute, compartment_id)
    except oci.exceptions.ServiceError as exc:
        log.error("Discovery failed: status=%s code=%s message=%s",
                  exc.status, exc.code, exc.message)
        if classify_error(exc) == "auth":
            log.error("Auth failure: is the API public key registered in the "
                      "console, and does the fingerprint in ~/.oci/config "
                      "match it? New keys can take a minute to activate.")
        return 2
    except Exception as exc:  # noqa: BLE001
        log.error("Discovery failed: %s", exc)
        return 2

    if existing is not None:
        record_success(describe_existing(existing))
        return 0

    if args.check:
        log.info("CHECK OK: config valid, %d ADs, subnet and image found, "
                 "no existing %s. Nothing launched.", len(ads), DISPLAY_NAME)
        if telegram_notify("Oracle poller --check OK on the tower: config "
                           "valid, subnet and image found. Telegram ping "
                           "is wired up."):
            log.info("Telegram test message sent.")
        else:
            log.info("Telegram not configured (no telegram.env); "
                     "skipping test message.")
        return 0

    rotation = build_rotation(len(ads))
    log.info("Polling every ~%ds (deadline %s). Rotation favors 2/12; "
             "1/12 and 1/6 sprinkled in.", INTERVAL_SECONDS, DEADLINE_TEXT)
    telegram_notify(
        f"Oracle poller armed on the tower: trying for {DISPLAY_NAME} "
        f"every ~{INTERVAL_SECONDS}s (2 OCPUs/12 GB favored) until "
        f"{DEADLINE_TEXT}. You'll get a ping here the moment it lands.")

    attempt = 0
    rotating_ad = 0
    limit_streak = 0
    while not _stop:
        if datetime.now() >= deadline:
            log.info("Deadline %s reached without capacity. Stopping; "
                     "extend ORACLE_POLLER_DEADLINE to keep polling.",
                     DEADLINE_TEXT)
            telegram_notify(
                f"Oracle poller stopped: deadline {DEADLINE_TEXT} reached "
                f"after {attempt} attempts, still no capacity. Extend "
                "ORACLE_POLLER_DEADLINE to keep polling.")
            return 0

        # Existence check once per rotation cycle (duplicate guard).
        if attempt % len(rotation) == 0 and attempt > 0:
            try:
                existing = existing_instance(compute, compartment_id)
            except Exception as exc:  # noqa: BLE001
                log.warning("Existence check failed (%s); continuing.", exc)
                existing = None
            if existing is not None:
                record_success(describe_existing(existing))
                return 0

        ocpus, memory_gb, ad_index = rotation[attempt % len(rotation)]
        if ad_index is None:
            ad_index = rotating_ad % len(ads)
            rotating_ad += 1
        ad_name = ads[ad_index]
        attempt += 1
        log.info("Attempt %d: %d OCPUs / %d GB in %s",
                 attempt, ocpus, memory_gb, ad_name)

        details = build_launch_details(
            compartment_id, ad_name, ocpus, memory_gb, subnet.id, image.id)
        try:
            instance = compute.launch_instance(details).data
        except oci.exceptions.ServiceError as exc:
            kind = classify_error(exc)
            log.info("  -> %s (status=%s code=%s): %s",
                     kind, exc.status, exc.code, exc.message)
            if kind == "capacity":
                limit_streak = 0
                sleep = INTERVAL_SECONDS + random.uniform(0, 15)
            elif kind == "throttle":
                sleep = THROTTLE_BACKOFF_SECONDS + random.uniform(0, 30)
            elif kind == "limit":
                limit_streak += 1
                if limit_streak >= 20:
                    log.error("LimitExceeded %d times in a row; this looks "
                              "like a real quota problem, not capacity. "
                              "Stopping for a human to look.", limit_streak)
                    telegram_notify(
                        "Oracle poller stopped: repeated LimitExceeded "
                        "errors look like a quota problem, not capacity. "
                        "Check journalctl -u oracle-poller on the tower.")
                    return 2
                sleep = THROTTLE_BACKOFF_SECONDS
            elif kind == "auth":
                if time.monotonic() - started < AUTH_GRACE_SECONDS:
                    log.info("  auth error inside grace window; retrying.")
                    sleep = INTERVAL_SECONDS
                else:
                    log.error("Auth failure after grace window; stopping. "
                              "Check the API key registration/fingerprint.")
                    telegram_notify(
                        "Oracle poller stopped: API auth failure. Check "
                        "the API key registration and ~/.oci/config on "
                        "the tower.")
                    return 2
            elif kind == "config":
                log.error("Configuration error; stopping so it can be fixed "
                          "instead of retried blindly.")
                telegram_notify(
                    "Oracle poller stopped: configuration error from "
                    f"Oracle ({exc.code}: {exc.message}). Check "
                    "journalctl -u oracle-poller on the tower.")
                return 2
            else:  # transient
                sleep = INTERVAL_SECONDS + random.uniform(0, 15)
        except Exception as exc:  # noqa: BLE001 - network blips etc.
            log.info("  -> transient error: %s", exc)
            sleep = INTERVAL_SECONDS + random.uniform(0, 15)
        else:
            public_ip, private_ip = fetch_public_ip(
                compute, network, compartment_id, instance.id)
            record_success([
                f"{DISPLAY_NAME} created after {attempt} attempt(s).",
                f"Instance OCID: {instance.id}",
                f"State: {instance.lifecycle_state}",
                f"Availability domain: {ad_name}",
                f"Shape: {SHAPE}, {ocpus} OCPUs / {memory_gb} GB",
                f"Public IPv4: {public_ip or '(not assigned yet; check console)'}",
                f"Private IPv4: {private_ip or '(unknown yet)'}",
                f"Recorded: {datetime.now().isoformat(timespec='seconds')}",
                "Next: delete the API key in the Oracle console, then set "
                "up Tailscale + Docker + Kuma + BOINC on the VM.",
            ])
            return 0

        # Interruptible sleep so SIGTERM stops promptly.
        end = time.monotonic() + sleep
        while not _stop and time.monotonic() < end:
            time.sleep(min(1.0, end - time.monotonic()))

    log.info("Stopped by signal after %d attempt(s).", attempt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
