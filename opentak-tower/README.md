# OpenTAKServer — tower (Home-server)

Snapshot saved 2026-12-16 (late update). Server: OpenTAKServer 1.7.13 in
`~/.opentakserver_venv` on the tower (Debian 13). Latest upstream at save
time: 1.8.0 — NOT upgraded yet, because a pip upgrade overwrites every
local patch below; reapply + retest after any upgrade. ATAK-CIV 5.6.0.12
on the phone; ATAK speed confirmed fine after ships were dropped.

## Contents
- `config.sanitized.yml` — live `~/ots/config.yml` with secret values
  replaced by `__SET_ON_SERVER__`. No real secrets in this repo.
- `patches/` — patch scripts and diffs applied 2026-12-16 (copies of
  `~/ots/patches/` scripts; timestamped backup dirs stay on the tower).
- `live-files/` — the three modified venv files exactly as running:
  - `opentakserver/eud_handler/EudHandler.py`
  - `opentakserver/blueprints/scheduled_jobs.py`
  - `adsbxcot/functions.py`
  (AISStream plugin files from the earlier snapshot are gone from the
  server — plugin uninstalled; snapshot pushes cannot delete, so stale
  copies may remain in git history/paths.)
- `nginx/rustdesk-api.conf` — live nginx include (see login routing fix).
- `mumble/mumble-ini-summary.txt` — non-secret Mumble ini settings.

## What the 2026-12-16 work does
- Planes: adsb.lol, 75 nm around Shawnee (39.0145,-94.8275), every
  3.5 min, plus on-connect live pull (60 s shared debounce via
  `~/ots/.adsb_last_pull`, 65 s retry if debounced), COT_STALE 300 s.
- Agency recognizer in adsbxcot: 28 known tails (KCPD 690/691/692, KHP,
  MSHP, LifeFlight/Childrens Mercy, MO Conservation, KS Wildlife) shown
  blue friendly with agency label; everything else neutral pink.
- Ships DROPPED 2026-12-16 evening: AISStream plugin uninstalled.
  Batched delivery (~800-marker flushes every 5 min) made ATAK
  snail-paced and ships weren't used. Ship-batching code remains in
  EudHandler.py — reinstalling the plugin alone would restore the
  slowness; revisit batching/bbox before any ship restoration.
- `OTS_RABBITMQ_TTL` 86400000 -> 300000 (5 min). EudHandler drops stale
  CoT on delivery (chat b-t-f and emergency b-a-o exempt, fail-open) and
  deletes per-EUD queues on disconnect.
- Contact callsigns present for planes (names on markers).
- Device profiles (DB rows, global, enrollment+connection+active):
  `atakControlOtherUserNotification=false` (note: dead code in ATAK-CIV,
  does not suppress new-marker notifications), `alert_vibration=true`,
  `alert_audible=false` (defaults force-restored so warning alerts and
  chat behave normally).
- D.A.R.S. 4.47 drone Remote ID plugin in the Plugin Update Server
  (install on enrollment+connection); downloaded and auto-starts on the
  phone. No server upgrade required.

## Mumble voice (2026-12-16 evening)
- `OTS_ENABLE_MUMBLE_AUTHENTICATION: true` + `ice="tcp -h 127.0.0.1
  -p 6502"` in the real ini `/etc/mumble/mumble-server.ini` (sslCert/
  sslKey/ice must be in the main section, not `[Ice]`). Mumla login =
  OpenTAK username + TAK password; verified working.
- Named channel `Beers` created (Root-only before). Presented cert is
  Let's Encrypt for the public hostname; cert/key live in the Murmur
  SQLite DB (DB overrides ini) and a certbot deploy hook
  (`/etc/letsencrypt/renewal-hooks/deploy/mumble-cert.sh`) refreshes
  DB+files on renewal.
- Vx in-ATAK voice TABLED: Vx 2.1 rejects every cert profile tried
  (LE, OpenTAK-CA variants, guide self-signed). Documented gap: QR
  enrollment (LE path) delivers no truststore/caLocation, so Vx's
  Trust Manager has no anchor for the OpenTAK CA; data-package import
  is the known path, declined for now. Mumla alongside ATAK is the
  working voice path.

## Web UI login routing fix (2026-12-16 evening)
RustDesk's nginx include claimed `/api/login`, `/api/users`,
`/api/logout`, `/api/currentUser` on the TAK hostname, hijacking the
OpenTAK web UI. `nginx/rustdesk-api.conf` now routes by referer:
browser requests from TAK pages go to OpenTAK, no-referer RustDesk
client requests go to the RustDesk API. Backup on tower:
`/root/rustdesk-api.conf.bak-20261216`.

## Meshtastic MQTT (2026-12-16 evening)
`OTS_ENABLE_MESHTASTIC: true`; mosquitto installed but PAUSED
(stopped+disabled) at owner's word — broker door on 8883 (nginx TLS
proxy to 127.0.0.1:1883) was anonymous. Config kept for later use:
gateway node MQTT to public hostname, TLS on, root topic
`opentakserver`, OpenTAK credentials; add downlink channel in web UI.

## Rollback
Timestamped backups on the tower under `~/ots/patches/backup-20261216-*/`.
Restore file, restart `opentakserver eud_handler eud_handler_ssl
cot_parser` (mediamtx untouched), verify all active.

## Notes
- `opentakserver.log` prints full plugin config incl. API keys at
  startup — do not share that log.
