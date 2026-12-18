#!/bin/sh
# Ship router logs to beers-server nightly before AdGuard restart.
DEST="sbeers@100.67.188.43"
KEY="REDACTED"
DATE=$(date +%Y%m%d-%H%M)
dbclient -y -i "$KEY" "$DEST" "mkdir -p ~/router-logs" || exit 1
logread | dbclient -y -i "$KEY" "$DEST" "cat > ~/router-logs/logread-$DATE.log"
dmesg | dbclient -y -i "$KEY" "$DEST" "cat > ~/router-logs/dmesg-$DATE.log"
