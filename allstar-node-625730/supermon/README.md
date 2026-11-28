# SuperMon customizations — AllStar node 625730 (KF0RIZ)

Customized SuperMon 7.4+ files for Sam's ASL3 node 625730, so a rebuild
doesn't mean redoing all the edits by hand. These are the live, verified
files as of Nov 28, 2026.

## What's in here

- `allmon.ini` — menu links (hub pages, node pages, fleet status, battery,
  DMR, CDM1250, Pi-star, TAK). **The two AMI `passwd` lines are redacted**
  to `YOUR_AMI_PASSWORD_HERE` — see "After restore" below.
- `global.inc` — identity (KF0RIZ, Shawnee, 625730), tab name
  ("625730 Cloud"), background color (#0b1e33), banner file.
- `supermon.css` — KC skyline palette (deep navy menu, sky-blue hover,
  sunset-orange active) + Ken Burns animation on the header banner.
- `background.jpg.b64` — Kansas City skyline banner (1224x560 crop),
  stored as base64 text because the GitHub push tool only handles UTF-8
  text files. `apply-supermon.sh` decodes it back to background.jpg.
- `rotator-data.php` — server-side data feed for the rotating banner
  (fetches hub AI/solar/aircraft, Kuma, NWS, node connections; 60s cache).
- `rotator.js` — rotates the 7 info slides every 6s with a fade.
- `rotator.css` — dark navy strip styling for the rotating banner.
- `header.inc` — header template, edited to include the rotating strip
  (below the banner photo, above the menu) + rotator.css/rotator.js.
- `index.html` — node homepage, SSH hostname fixed to Allstar.local.
- `apply-supermon.sh` — restores these files onto a rebuilt node.

## Restore (on a rebuilt node)

1. Install SuperMon 7.4+ first (stock), then copy this folder to the node
   (e.g. via `scp` — the node takes scp, unlike the travel router).
2. Run as root, from inside this folder:
   `sh apply-supermon.sh`
   It backs up the stock files (`*.bak-<date>`) before overwriting.
3. **After restore:** edit `/var/www/html/supermon/allmon.ini` and put the
   real AMI password on the two `passwd=` lines (nodes 625730 and 1999).
   The repo copy has placeholders on purpose — never commit the real one.
4. Reload the page at https://625730.nodes.allstarlink.org/supermon/
   (no service restart needed — these are web files, not services).

## Notes

- Files live in `/var/www/html/supermon/` on the node (index.html is in
  `/var/www/html/`). They are owned by root:www-data; use sudo to edit.
- The old banner was a symlink (`background.jpg -> Cape_Coral_yard.jpg`).
  The Cape photo is preserved in the repo history, not in this folder.
- Menu links that are intentionally NOT here (kept private): Guacamole,
  Immich, Nextcloud, AdGuard. They are not linked from the public page.
- The rotating info banner (node/hub/fleet/solar/aircraft/weather/time)
  is included: rotator-data.php + rotator.js + rotator.css + header.inc.
