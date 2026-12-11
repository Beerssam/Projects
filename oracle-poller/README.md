# Oracle A1 capacity poller

Patiently asks Oracle's API for Sam's Always Free `VM.Standard.A1.Flex`
instance ("Oracle-vm", Canonical Ubuntu 24.04 aarch64, us-chicago-1) until
capacity opens, rotating across AD-1/2/3 and favoring 2 OCPUs / 12 GB
(1/12 and 1/6 sprinkled in). Runs on the tower under systemd.

Why: console attempts twice a day kept hitting "Out of capacity" (Dec 9-10,
2026). Capacity openings are random and brief; polling every ~60 s is how
most people land these.

## Safety rails

- Checks "Oracle-vm" does not already exist before launching; never duplicates.
- Reuses the existing VCN `vcn-20261209-1041` / subnet `subnet-20261209-1041`;
  creates no networking. Refuses to guess if they are missing.
- Shape hard-coded to the Always Free-eligible A1.Flex; sizes inside the
  2 OCPU / 12 GB allowance. No upgrade, no paid tier, ever.
- Retries only on capacity/throttle/transient errors; stops loudly on auth
  or config errors. Backs off 5 minutes when Oracle throttles.
- Self-stops 2026-12-24 23:59 local unless `ORACLE_POLLER_DEADLINE` is extended.
- API private key is generated on the tower, never leaves it, never logged.
  **Delete the API key in the Oracle console once the VM exists.**

## One-time setup (tower)

1. Generate the API signing key on the tower (private key stays there):

   ```
   mkdir -p ~/.oci ~/oracle-poller
   chmod 700 ~/.oci
   openssl genrsa -out ~/.oci/oci_api_key.pem 2048
   chmod 600 ~/.oci/oci_api_key.pem
   openssl rsa -pubout -in ~/.oci/oci_api_key.pem -out ~/.oci/oci_api_key_public.pem
   cat ~/.oci/oci_api_key_public.pem
   ```

2. Register the public key: Oracle console -> profile icon (top right) ->
   **My profile** -> **API keys** -> **Add API key** -> **Paste a public
   key** -> paste -> **Add**. Copy the configuration file preview it shows.

3. Write `~/.oci/config` from that preview, with
   `key_file=/home/sbeers/.oci/oci_api_key.pem` and `region=us-chicago-1`,
   then `chmod 600 ~/.oci/config`.

4. Install the poller and validate (launches nothing):

   ```
   sudo apt install -y python3-venv
   python3 -m venv ~/oracle-poller/venv
   ~/oracle-poller/venv/bin/pip install --upgrade pip oci
   curl -fsSL "https://raw.githubusercontent.com/Beerssam/Projects/main/oracle-poller/oracle_poller.py?v=1" -o ~/oracle-poller/oracle_poller.py
   ~/oracle-poller/venv/bin/python ~/oracle-poller/oracle_poller.py --check
   ```

   Success: `CHECK OK: config valid, 3 ADs, subnet and image found...`

5. Arm it as a service:

   ```
   curl -fsSL "https://raw.githubusercontent.com/Beerssam/Projects/main/oracle-poller/oracle-poller.service?v=1" -o ~/oracle-poller/oracle-poller.service
   sudo cp ~/oracle-poller/oracle-poller.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now oracle-poller
   journalctl -u oracle-poller -n 20 --no-pager
   ```

## Telegram ping (know the moment it lands)

1. In Telegram, message **@BotFather** -> `/newbot` -> name it (e.g.
   "Beers Oracle Poller") -> copy the bot token. Do not paste the token
   into chat anywhere; it goes only into the file below.
2. Open your new bot and send it any message (e.g. "hi") so it can reply.
3. On the tower, get your chat ID (paste your token in place of `<TOKEN>`):

   ```
   curl -s "https://api.telegram.org/bot<TOKEN>/getUpdates" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['result'][-1]['message']['chat']['id'])"
   ```

4. Write `~/oracle-poller/telegram.env` (nano), then `chmod 600` it:

   ```
   TELEGRAM_BOT_TOKEN=<token from BotFather>
   TELEGRAM_CHAT_ID=<chat id from step 3>
   ```

`--check` sends a test message so you know the ping works before arming.
The poller then messages you when it arms, the moment the VM lands (with
its IPs), and if it stops on a fatal error or the deadline.

## Watching / stopping

- Live log: `journalctl -u oracle-poller -f` or `tail -f ~/oracle-poller/poller.log`
- Success writes `~/oracle-poller/SUCCESS.txt`, sends the Telegram ping,
  and the service exits.
  (The twice-daily browser attempt also notices the VM exists and reports it.)
- Stop: `sudo systemctl disable --now oracle-poller`
- Rollback: stop the service, `rm -rf ~/oracle-poller`, delete the API key
  in the console, optionally `rm -rf ~/.oci`.

## After it lands

1. Delete the API key (console -> My profile -> API keys).
2. SSH in from the tower with `~/.ssh/oracle-vm`.
3. Build plan: Tailscale, Docker, Uptime Kuma + BOINC from day one
   (Oracle idle-reclaim measures utilization, not uptime), nightly Kuma
   data backup to the tower.
