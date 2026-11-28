#!/bin/sh
# Photograph the AI dashboard ADS-B map for Sam's QRZ page.
# Runs on the Allstar-Hub; output is served by hub Apache from /var/www/html.
# The dashboard page never goes idle (live stream + polling), so do NOT use
# --virtual-time-budget (it hangs forever); cap the load wait with --timeout
# and guard the whole run with an outer timeout so cron can never pile up.
OUT=/var/www/html/adsb.png
TMP=/tmp/adsb_shot.png
rm -f "$TMP"
timeout -s KILL 100 chromium --headless --no-sandbox --disable-gpu --disable-dev-shm-usage --ignore-certificate-errors --hide-scrollbars --window-size=1160,760 --timeout=20000 --screenshot="$TMP" https://127.0.0.1/adsb_frame.html >/dev/null 2>&1
if [ -s "$TMP" ]; then cp "$TMP" "$OUT"; fi
