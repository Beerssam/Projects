# Sam-approved 20261216 ATAK notification flood fix. Validates every anchor
# exactly once before writing any file; aborts unchanged on mismatch.
import sys
from pathlib import Path
SP = Path.home() / ".opentakserver_venv/lib/python3.13/site-packages"
JOBS = []
def job(path, pairs):
    JOBS.append((path, pairs))
job(Path.home() / "ots/config.yml", [
    ("OTS_RABBITMQ_TTL: '86400000'", "OTS_RABBITMQ_TTL: '300000'"),
    ("OTS_AISSTREAM_PLUGIN_BBOX: [[[24.0, -98.0], [45.0, -66.0]]]",
     "OTS_AISSTREAM_PLUGIN_BBOX: [[[38.7, -95.3], [39.4, -94.2]]]") ,
])
job(SP / "adsbxcot/functions.py", [
    ('    contact = ET.Element("contact")\n    contact.set("callsign", str(callsign))\n\n',
     '    # contact removed 20261216 ATAK flood fix; flight/hex remain in remarks\n'),
    ("    detail.append(contact)\n", ""),
])
job(SP / "ots_aisstream_plugin/WebsocketWrapper.py", [
    ('        event = add_detail(event, "contact", {"callsign": ship_name})\n',
     '        # contact removed 20261216; ship name remains in remarks\n'),
])
job(SP / "ots_aisstream_plugin/cot_generator.py", [
    ('"time": iso8601_string_from_datetime(stale_time),',
     '"time": iso8601_string_from_datetime(start_time),'),
])
ON_OLD = "    def on_message(self, unused_channel, basic_deliver, properties, body):\n"
ON_OLD += "        try:\n"
ON_OLD += "            body = json.loads(body)\n"
ON_OLD += "            if body[\"uid\"] != self.uid:\n"
ON_OLD += "                self.request.send(body[\"cot\"].encode())\n"
ON_NEW = "\n".join([
    '    def on_message(self, unused_channel, basic_deliver, properties, body):',
    '        try:',
    '            body = json.loads(body)',
    '            # Drop stale CoT on delivery (20261216); fail open on errors.',
    '            # Chat (b-t-f) and emergency/alert (b-a-o) are exempt.',
    '            try:',
    '                event = BeautifulSoup(body.get("cot", ""), "xml").find("event")',
    '                stale = event.get("stale") if event else None',
    '                etype = event.get("type", "") if event else ""',
    '                if stale and not etype.startswith(("b-t-f", "b-a-o")):',
    '                    stale_time = datetime.datetime.fromisoformat(stale.replace("Z", "+00:00"))',
    '                    if stale_time.tzinfo is None:',
    '                        stale_time = stale_time.replace(tzinfo=datetime.timezone.utc)',
    '                    if stale_time < datetime.datetime.now(datetime.timezone.utc):',
    '                        self.logger.debug(f"Dropping stale CoT type={etype} stale={stale}")',
    '                        return',
    '            except Exception:',
    '                pass  # fail open: forward as before',
    '            if body["uid"] != self.uid:',
    '                self.request.send(body["cot"].encode())',
]) + "\n"
Q_OLD = "            for bind in self.bound_queues:\n"
Q_OLD += "                self.rabbit_channel.queue_unbind(\n"
Q_OLD += "                    exchange=bind[\"exchange\"], queue=bind[\"queue\"], routing_key=bind[\"routing_key\"]\n"
Q_OLD += "                )\n"
Q_NEW = Q_OLD + "\n".join([
    '            # Delete per-EUD queues so they do not persist (20261216).',
    '            # Declare args unchanged: avoids PRECONDITION_FAILED.',
    '            for queue in {self.uid, self.callsign}:',
    '                if queue:',
    '                    try:',
    '                        self.rabbit_channel.queue_delete(queue=queue)',
    '                    except Exception:',
    '                        self.logger.exception(f"Failed to delete queue {queue}")',
]) + "\n"
job(SP / "opentakserver/eud_handler/EudHandler.py", [
    (ON_OLD, ON_NEW),
    (Q_OLD, Q_NEW),
])
prepared = []
for path, pairs in JOBS:
    text = path.read_text()
    for old, new in pairs:
        count = text.count(old)
        if count != 1:
            print(f"ABORT {path}: count={count} anchor={old[:100]!r}")
            sys.exit(1)
        text = text.replace(old, new)
    prepared.append((path, text))
for path, text in prepared:
    path.write_text(text)
    print(f"PATCHED {path}")
print("ALL_PATCHES_OK")
