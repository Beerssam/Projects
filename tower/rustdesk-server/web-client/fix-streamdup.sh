#!/bin/bash
# fix-streamdup.sh -- v2. The tower's nginx.conf (inherited from the Pi5)
# already carries a stream{} block including /etc/nginx/streams-enabled/*,
# so the v1 setup script's own stream{} wrapper registered as a duplicate
# and nginx -t stopped it before any reload. This removes the v1 pieces,
# drops the two server blocks into the streams-enabled directory the
# existing block already includes, then finishes the remaining steps
# (reload, REDIRECT rules). Run once, on the TOWER.
set -euo pipefail

# 1) remove any v1 pieces (include line + standalone stream file)
sudo sed -i '/rustdesk-stream\.conf/d' /etc/nginx/nginx.conf
sudo rm -f /etc/nginx/rustdesk-stream.conf

# 2) confirm the existing stream include dir is really there
grep -q 'streams-enabled' /etc/nginx/nginx.conf || {
  echo "ERROR: no streams-enabled include in nginx.conf -- stop and report." >&2
  exit 1
}
sudo mkdir -p /etc/nginx/streams-enabled

# 3) cert lineage
LINEAGE=$(sudo ls /etc/letsencrypt/live | grep '^beershome\.ddns\.net' | head -1)
[ -n "$LINEAGE" ] || { echo "ERROR: no beershome cert lineage found" >&2; exit 1; }
echo "cert lineage: $LINEAGE"
CERT=/etc/letsencrypt/live/$LINEAGE/fullchain.pem
KEY=/etc/letsencrypt/live/$LINEAGE/privkey.pem
sudo test -f "$CERT" && sudo test -f "$KEY"

# 4) server blocks (no stream{} wrapper -- nginx.conf's block provides it)
sudo tee /etc/nginx/streams-enabled/rustdesk.conf >/dev/null <<EOF
# RustDesk web-client TLS front door (Dec 3 2026)
server {
    listen 22118 ssl;
    ssl_certificate $CERT;
    ssl_certificate_key $KEY;
    proxy_pass 127.0.0.1:21118;
    proxy_connect_timeout 10s;
    proxy_timeout 3600s;
}
server {
    listen 22119 ssl;
    ssl_certificate $CERT;
    ssl_certificate_key $KEY;
    proxy_pass 127.0.0.1:21119;
    proxy_connect_timeout 10s;
    proxy_timeout 3600s;
}
EOF
sudo nginx -t
sudo systemctl reload nginx

# 5) REDIRECT rules (idempotent) + persist
for pair in "21118 22118" "21119 22119"; do
  set -- $pair
  sudo iptables -t nat -C PREROUTING -i enp2s0 -p tcp --dport "$1" -j REDIRECT --to-ports "$2" 2>/dev/null || \
  sudo iptables -t nat -A PREROUTING -i enp2s0 -p tcp --dport "$1" -j REDIRECT --to-ports "$2"
done
sudo netfilter-persistent save

echo
echo "Receipts:"
sudo iptables -t nat -S PREROUTING | grep REDIRECT || true
echo | openssl s_client -connect 127.0.0.1:22118 -servername beershome.ddns.net 2>/dev/null | grep -E 'subject=|Verify return code' || true
echo "DONE -- retest from the phone on 5G."
