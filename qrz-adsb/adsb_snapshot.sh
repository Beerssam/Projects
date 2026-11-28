#!/bin/sh
# Photograph the AI dashboard ADS-B map for Sam's QRZ page.
# Runs on the Allstar-Hub; output is served by hub Apache from /var/www/html.
OUT=/var/www/html/adsb.png
TMP=/tmp/adsb_shot.png
rm -f "$TMP"
chromium --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --ignore-certificate-errors --hide-scrollbars --window-size=1160,760 --virtual-time-budget=30000 --timeout=45000 --screenshot="$TMP" https://127.0.0.1:9443/adsb_frame.html >/dev/null 2>&1
if [ -s "$TMP" ]; then cp "$TMP" "$OUT"; fi
