#!/bin/bash
# setup-rustdesk-tls.sh -- TLS front door for the RustDesk web client.
# The v1 web client dials wss://beershome.ddns.net:21118 (ID) and :21119
# (relay) directly, but hbbs/hbbr speak PLAIN websockets on those ports
# and already own them, so nginx's stream module terminates TLS on
# 22118/22119 with the beershome cert and passes plain traffic through;
# iptables REDIRECT steers only external-interface (enp2s0) arrivals on
# 21118/21119 to those listeners. Local and ZeroTier traffic to hbbs is
# untouched. Requires libnginx-mod-stream. Run once, on the TOWER.
# Gateway side (Sam, separately): forward TCP 21118 + 21119 to the tower.
set -euo pipefail

# 0) stream module present?
[ -f /usr/lib/nginx/modules/ngx_stream_module.so ] || {
  echo "ERROR: stream module missing -- first: sudo apt-get install -y libnginx-mod-stream" >&2
  exit 1
}

# 1) find the beershome cert lineage
LINEAGE=$(sudo ls /etc/letsencrypt/live | grep '^beershome\.ddns\.net' | head -1)
[ -n "$LINEAGE" ] || { echo "ERROR: no beershome cert lineage found" >&2; exit 1; }
echo "cert lineage: $LINEAGE"
CERT=/etc/letsencrypt/live/$LINEAGE/fullchain.pem
KEY=/etc/letsencrypt/live/$LINEAGE/privkey.pem
sudo test -f "$CERT" && sudo test -f "$KEY"

# 2) stream config + include (backup first; nginx -t gates the reload)
mkdir -p ~/nginx-backups
sudo cp /etc/nginx/nginx.conf ~/nginx-backups/nginx.conf.bak-20261203-rustdeskstream
sudo tee /etc/nginx/rustdesk-stream.conf >/dev/null <<EOF
# RustDesk web-client TLS front door (Dec 3 2026)
# Browsers dial wss://beershome.ddns.net:21118/21119 directly; hbbs/hbbr
# speak plain websockets on the same numbers, so nginx terminates TLS
# on 22118/22119 and iptables REDIRECT steers outside arrivals there.
stream {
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
}
EOF
grep -q 'rustdesk-stream.conf' /etc/nginx/nginx.conf || \
  echo 'include /etc/nginx/rustdesk-stream.conf;' | sudo tee -a /etc/nginx/nginx.conf >/dev/null
sudo nginx -t
sudo systemctl reload nginx

# 3) REDIRECT rules (idempotent) + persist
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
echo "DONE -- gateway forwards (21118/21119) + phone retest on 5G remain."
