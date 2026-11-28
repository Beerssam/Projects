#!/bin/sh
# Photograph the AI dashboard ADS-B map for Sam's QRZ page.
# Runs on the Allstar-Hub; output is served by hub Apache from /var/www/html.
# The dashboard page never goes idle (live stream + polling), so do NOT use
# --virtual-time-budget (it hangs forever). Instead the frame page holds its
# own load event open ~8s via a slow stylesheet served by adsb_delay.py,
# which gives the map time to be fitted before the screenshot fires.
OUT=/var/www/html/adsb.png
TMP=/tmp/adsb_shot.png
rm -f "$TMP"
pkill -f adsb_delay.py 2>/dev/null
sleep 1
nohup python3 /home/asl/adsb_delay.py >/dev/null 2>&1 &
timeout -s KILL 110 chromium --headless --no-sandbox --disable-gpu --disable-dev-shm-usage --ignore-certificate-errors --hide-scrollbars --window-size=1160,760 --timeout=30000 --screenshot="$TMP" https://127.0.0.1/adsb_frame.html >/dev/null 2>&1
pkill -f adsb_delay.py 2>/dev/null
if [ -s "$TMP" ]; then cp "$TMP" "$OUT"; fi
