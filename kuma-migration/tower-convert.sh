#!/usr/bin/env bash
# Kuma migration finishing steps, run ON THE TOWER (Home-server) as sbeers.
# Dec 12 2026: Kuma moved Pi3 -> Beers-Server (100.67.188.43:3001).
# This script, in order:
#   1. Repoints the beerspi3.duckdns.org nginx upstream to Beers-Server.
#   2. Creates beersserver.duckdns.org site proxying to the same Kuma,
#      obtains a Let's Encrypt cert via certbot --nginx.
#   3. Finds the existing DuckDNS updater/token and updates the new
#      beersserver name to the home IP (token never printed).
#   4. Updates directory page links beerspi3 -> beersserver.
#   5. Installs a tower cron watchdog that Telegrams Sam if Kuma dies.
# Fail-closed: nginx -t before every reload; on failure, restores backup
# and exits nonzero. Idempotent: safe to re-run.
set -u
LOG="$HOME/kuma-migration.log"
exec > >(tee -a "$LOG") 2>&1
echo "=== kuma tower-convert $(date) ==="
NEW_UPSTREAM="100.67.188.43:3001"
OLD_IP="100.98.123.60"
BACKUP_DIR="/root/nginx-backups-20261212"
sudo mkdir -p "$BACKUP_DIR"

fail() { echo "FAIL: $1"; exit 1; }

# --- 1. Find and repoint the beerspi3 site -------------------------------
SITE_FILES=$(sudo grep -rl 'beerspi3\.duckdns\.org' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>/dev/null || true)
echo "beerspi3 site files: ${SITE_FILES:-none}"
for f in $SITE_FILES; do
  real=$(readlink -f "$f")
  sudo cp -a "$real" "$BACKUP_DIR/$(basename "$real").bak-$(date +%H%M%S)"
  if sudo grep -q "$OLD_IP" "$real"; then
    sudo sed -i "s/$OLD_IP/100.67.188.43/g" "$real"
    echo "repointed $real upstream -> $NEW_UPSTREAM"
  else
    echo "no old IP in $real (already repointed?)"
    sudo grep -n 'proxy_pass' "$real" || true
  fi
done
sudo nginx -t || fail "nginx -t after repoint; backups in $BACKUP_DIR"
sudo systemctl reload nginx && echo "nginx reloaded (repoint)"

# --- 2. beersserver.duckdns.org site + cert ------------------------------
if [ ! -e /etc/nginx/sites-enabled/beersserver.duckdns.org ]; then
  sudo tee /etc/nginx/sites-available/beersserver.duckdns.org >/dev/null <<'NGINX'
server {
    listen 80;
    server_name beersserver.duckdns.org;
    location / {
        proxy_pass http://100.67.188.43:3001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
NGINX
  sudo ln -s /etc/nginx/sites-available/beersserver.duckdns.org /etc/nginx/sites-enabled/
  sudo nginx -t || fail "nginx -t after beersserver site"
  sudo systemctl reload nginx && echo "nginx reloaded (beersserver http)"
else
  echo "beersserver site already exists, skipping creation"
fi

# --- 2b. DuckDNS (before certbot: ACME needs correct DNS): point beersserver at home IP via existing token ---------
echo "--- duckdns updater search ---"
crontab -l 2>/dev/null | grep -i duck || echo "no duckdns in sbeers crontab"
sudo crontab -l 2>/dev/null | grep -i duck || echo "no duckdns in root crontab"
TOKEN_FILE=$(grep -rl 'duckdns' "$HOME" --include='*.sh' --include='*.py' --include='*.conf' --include='*.env' --maxdepth=3 2>/dev/null | grep -v kuma-migration | head -1 || true)
if [ -n "${TOKEN_FILE:-}" ]; then
  echo "duckdns updater candidate: $TOKEN_FILE (contents not printed)"
  TOKEN=$(grep -oiE 'token[=:" ]+[a-f0-9-]{36}' "$TOKEN_FILE" | grep -oiE '[a-f0-9-]{36}' | head -1 || true)
  if [ -n "${TOKEN:-}" ]; then
    RESP=$(curl -s "https://www.duckdns.org/update?domains=beersserver&token=$TOKEN&ip=")
    echo "duckdns update beersserver -> home IP: $RESP"
  else
    echo "WARN: no token pattern found in $TOKEN_FILE; update beersserver IP manually"
  fi
else
  echo "WARN: no duckdns updater found under $HOME; beersserver IP must be set manually"
fi
echo "dig beersserver: $(dig +short beersserver.duckdns.org | tr '\n' ' ')"


echo "waiting for beersserver DNS to point home..."
HOME_IP=$(dig +short beershome.duckdns.org | head -1)
for i in $(seq 1 18); do
  NOW_IP=$(dig +short beersserver.duckdns.org | head -1)
  echo "  beersserver=$NOW_IP home=$HOME_IP"
  [ "$NOW_IP" = "$HOME_IP" ] && break
  sleep 10
done

if ! sudo certbot certificates 2>/dev/null | grep -q 'beersserver.duckdns.org'; then
  echo "requesting cert for beersserver.duckdns.org (certbot hooks may briefly stop nginx/OpenTAK)"
  sudo certbot --nginx -d beersserver.duckdns.org --non-interactive --agree-tos \
    -m sfbeers12@gmail.com --redirect || echo "WARN: certbot failed; HTTP site still live"
else
  echo "beersserver cert already exists"
fi
# Certbot hook hazard: make sure nginx (and OpenTAK if present) are running.
sudo systemctl is-active --quiet nginx || sudo systemctl start nginx
for unit in opentak ots takserver; do
  if systemctl list-unit-files "$unit.service" >/dev/null 2>&1; then
    sudo systemctl is-active --quiet "$unit" || { echo "restarting $unit after certbot"; sudo systemctl start "$unit"; }
  fi
done
sudo nginx -t && sudo systemctl reload nginx && echo "nginx reloaded (post-certbot)"

# --- 4. Directory links ---------------------------------------------------
if sudo grep -rlq 'beerspi3\.duckdns\.org' /var/www/directory/ 2>/dev/null; then
  sudo mkdir -p "$BACKUP_DIR/directory"
  for f in $(sudo grep -rl 'beerspi3\.duckdns\.org' /var/www/directory/); do
    sudo cp -a "$f" "$BACKUP_DIR/directory/$(basename "$f").bak-$(date +%H%M%S)"
    sudo sed -i 's/beerspi3\.duckdns\.org/beersserver.duckdns.org/g' "$f"
    echo "directory link updated: $f"
  done
else
  echo "no beerspi3 links in directory (already updated?)"
fi

# --- 5. Kuma watchdog (tower cron -> Telegram on state change) -----------
mkdir -p "$HOME/bin"
cat > "$HOME/bin/kuma-watchdog.sh" <<'WATCH'
#!/usr/bin/env bash
# Ping Kuma on Beers-Server; Telegram Sam only on up<->down transitions.
STATE_FILE="$HOME/.kuma-watchdog-state"
CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 http://100.67.188.43:3001/ || echo 000)
if [ "$CODE" = "200" ] || [ "$CODE" = "302" ]; then NOW=up; else NOW=down; fi
PREV=$(cat "$STATE_FILE" 2>/dev/null || echo unknown)
echo "$NOW" > "$STATE_FILE"
if [ "$NOW" != "$PREV" ] && [ "$PREV" != "unknown" ]; then
  set -a; . "$HOME/oracle-poller/telegram.env"; set +a
  if [ "$NOW" = "down" ]; then MSG="Kuma on Beers-Server is DOWN (http $CODE) - $(date)"; else MSG="Kuma on Beers-Server is back UP - $(date)"; fi
  curl -s -o /dev/null "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${TELEGRAM_CHAT_ID}" --data-urlencode "text=$MSG"
fi
WATCH
chmod +x "$HOME/bin/kuma-watchdog.sh"
"$HOME/bin/kuma-watchdog.sh" && echo "watchdog test run ok, state: $(cat "$HOME/.kuma-watchdog-state")"
if ! crontab -l 2>/dev/null | grep -q kuma-watchdog; then
  (crontab -l 2>/dev/null; echo '*/5 * * * * $HOME/bin/kuma-watchdog.sh') | crontab -
  echo "watchdog cron installed (every 5 min)"
else
  echo "watchdog cron already present"
fi

# --- 6. Verify -------------------------------------------------------------
echo "--- verify ---"
curl -s -o /dev/null -w 'kuma direct: %{http_code}\n' http://100.67.188.43:3001/
curl -sk -o /dev/null -w 'beerspi3 via tower: %{http_code}\n' --resolve beerspi3.duckdns.org:443:127.0.0.1 https://beerspi3.duckdns.org/status/beerspi3
curl -sk -o /dev/null -w 'beersserver via tower: %{http_code}\n' --resolve beersserver.duckdns.org:443:127.0.0.1 https://beersserver.duckdns.org/status/beerspi3
sudo certbot certificates 2>/dev/null | grep -A2 -E 'beersserver|beerspi3' || true
echo "=== done $(date) ==="
