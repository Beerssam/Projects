# OpenTAKServer — tower (Home-server)

Snapshot saved 2026-12-16. Server: OpenTAKServer 1.7.13 in
`~/.opentakserver_venv` on the tower (Debian 13). Latest upstream at save
time: 1.8.0 — NOT upgraded yet, because a pip upgrade overwrites every
local patch below; reapply + retest after any upgrade.

## Contents
- `config.sanitized.yml` — live `~/ots/config.yml` with secret values
  replaced by `__SET_ON_SERVER__`. No real secrets in this repo.
- `patches/` — patch scripts and diffs applied 2026-12-16 (copies of
  `~/ots/patches/` scripts; timestamped backup dirs stay on the tower).
- `live-files/` — the five modified venv files exactly as running:
  - `opentakserver/eud_handler/EudHandler.py`
  - `opentakserver/blueprints/scheduled_jobs.py`
  - `adsbxcot/functions.py`
  - `ots_aisstream_plugin/WebsocketWrapper.py`
  - `ots_aisstream_plugin/cot_generator.py`

## What the 2026-12-16 work does
- Planes: adsb.lol, 75 nm around Shawnee (39.0145,-94.8275), every
  3.5 min, plus on-connect live pull (60 s shared debounce via
  `~/ots/.adsb_last_pull`, 65 s retry if debounced), COT_STALE 300 s.
- Agency recognizer in adsbxcot: 28 known tails (KCPD 690/691/692, KHP,
  MSHP, LifeFlight/Childrens Mercy, MO Conservation, KS Wildlife) shown
  blue friendly with agency label; everything else neutral pink.
- Ships: AISStream plugin, bbox Gulf-to-Great-Lakes
  `[[[24.0,-98.0],[45.0,-66.0]]]`. Delivery batched per EUD: buffer
  latest position per MMSI, first flush 45 s after connect (live picture
  on entry), then every 5 min. Planes/chat/people/alerts not batched.
  Why: ATAK notifies on every new marker UID and recycles 5 notification
  slots, so a continuous ship stream constantly refreshes notifications.
- `OTS_RABBITMQ_TTL` 86400000 -> 300000 (5 min). EudHandler drops stale
  CoT on delivery (chat b-t-f and emergency b-a-o exempt, fail-open) and
  deletes per-EUD queues on disconnect.
- cot_generator event-time bug fixed (was future-dated +1 h).
- Contact callsigns present for ships and planes (names on markers).
- Device profiles (DB rows, global, enrollment+connection+active):
  `atakControlOtherUserNotification=false` (note: dead code in ATAK-CIV,
  does not suppress new-marker notifications), `alert_vibration=true`,
  `alert_audible=false` (defaults force-restored so warning alerts and
  chat behave normally).

## Rollback
Timestamped backups on the tower under `~/ots/patches/backup-20261216-*/`.
Restore file, restart `opentakserver eud_handler eud_handler_ssl
cot_parser` (mediamtx untouched), verify all active.

## Notes
- D.A.R.S. drone Remote ID plugin (ATAK-CIV 5.6) planned via the built-in
  Plugin Update Server; no server upgrade required.
- `opentakserver.log` prints full AIS plugin config incl. API key at
  startup — do not share that log.
