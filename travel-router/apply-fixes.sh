#!/bin/sh
# apply-fixes.sh -- GL.iNet GL-MT3000 (Beryl AX) travel router
#
# Re-applies the router-side state that a firmware update or factory
# reset can wipe, for the beerswifi.duckdns.org setup:
#   1. oui-httpd allowed_host entry  (panel access by name)
#   2. AdGuard Home UCI toggles      (enabled / dns / vpn tunnels)
#   3. Pi5 SSH public key in dropbear authorized_keys (cert delivery)
#   4. nginx gl-conf.d include      (/adguardhome/ proxy to AdGuard :3000)
#
# Idempotent: checks before changing, backs up before touching,
# verifies by read-back at the end. Run as root ON the router:
#   sh apply-fixes.sh
#
# NOT covered here:
#   - The TLS cert/key themselves. The Pi5 delivers those; if they were
#     wiped, re-run the deploy from the Pi5 (see README.md).
#   - The router's ZeroTier identity. If that is lost the router gets a
#     new ZeroTier address and the DNS record must be re-pointed --
#     a bigger rebuild than this script.

DATE=$(date +%Y%m%d-%H%M%S)

if [ "$(id -u)" != "0" ]; then
  echo "ERROR: run this as root on the router."
  exit 1
fi

# --- backups -------------------------------------------------------------
for f in /etc/config/oui-httpd /etc/config/adguardhome /etc/dropbear/authorized_keys; do
  if [ -f "$f" ]; then
    cp "$f" "$f.bak-$DATE" && echo "backup: $f.bak-$DATE"
  fi
done

# --- 1. panel-by-name host gate ------------------------------------------
# GL's nginx Lua gate (oui-access.lua) 403s any Host not on this list,
# which leaves the panel app spinning at #/login when reached by name.
if uci get oui-httpd.main.allowed_host 2>/dev/null | tr ' ' '\n' | grep -qx 'beerswifi.duckdns.org'; then
  echo "allowed_host: beerswifi.duckdns.org already present -- ok"
else
  uci add_list oui-httpd.main.allowed_host=beerswifi.duckdns.org
  uci commit oui-httpd
  echo "allowed_host: ADDED beerswifi.duckdns.org"
fi

# --- 2. AdGuard Home toggles ----------------------------------------------
AGH_CHANGED=0
for kv in enabled=1 dns_enabled=1 override_vpn=1; do
  k=${kv%%=*}; v=${kv#*=}
  cur=$(uci get adguardhome.config.$k 2>/dev/null)
  if [ "$cur" != "$v" ]; then
    uci set adguardhome.config.$k=$v
    AGH_CHANGED=1
    echo "adguardhome.$k: was '$cur', set to $v"
  else
    echo "adguardhome.$k: already $v -- ok"
  fi
done
uci commit adguardhome
if [ "$AGH_CHANGED" = "1" ]; then
  echo "Restarting AdGuard Home (note: its init script also reloads the firewall)..."
  /etc/init.d/adguardhome restart
fi

# --- 3. Pi5 SSH key (rides the acme.sh cert deploy hook) -------------------
PI5_PUBKEY="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOaM1ThJP2hmMrkPkuS1QgZtPJ6iGVv4IrYhHRdZ6bdp sbeers@PI5-TAKserver"
AK=/etc/dropbear/authorized_keys
mkdir -p /etc/dropbear
touch "$AK"
chmod 600 "$AK"
if grep -qF "$PI5_PUBKEY" "$AK"; then
  echo "authorized_keys: Pi5 key already present -- ok"
else
  echo "$PI5_PUBKEY" >> "$AK"
  echo "authorized_keys: ADDED Pi5 key"
fi

# --- 4. nginx gl-conf.d include (AdGuard Home /adguardhome/ proxy) ---------
# The Nov 27 firmware update rewrote /etc/nginx/conf.d/gl.conf and dropped
# the include that loads /etc/nginx/gl-conf.d/ (adg.conf), so the GL panel's
# "Settings Page" link to /adguardhome/ 404s even though AdGuard itself
# keeps filtering. (The proxy file itself is rebuilt by section 5 -- the
# AdGuard plugin deletes it on stop and may not regenerate it.)
# NOTE: the `index gl_home.html;` line is OUTSIDE the server block, so the
# include must go right after `server {`, not after `index` -- a location
# directive at http level would fail nginx -t.
GLCONF=/etc/nginx/conf.d/gl.conf
if grep -q 'include /etc/nginx/gl-conf.d/\*.conf;' "$GLCONF" 2>/dev/null; then
  echo "nginx gl-conf.d include: already present -- ok"
else
  cp "$GLCONF" "$GLCONF.bak-$DATE" && echo "backup: $GLCONF.bak-$DATE"
  sed -i '/^server {/a\    include /etc/nginx/gl-conf.d/*.conf;' "$GLCONF"
  if nginx -t 2>&1 | grep -q 'test is successful'; then
    kill -HUP "$(cat /var/run/nginx.pid)"
    sleep 2
    echo "nginx gl-conf.d include: ADDED and reloaded"
  else
    echo "ERROR: nginx -t failed after edit -- restoring backup"
    cp "$GLCONF.bak-$DATE" "$GLCONF"
    kill -HUP "$(cat /var/run/nginx.pid)"
    echo "nginx gl-conf.d include: RESTORED original, check manually"
  fi
fi

# --- 5. AdGuard nginx proxy (adg.conf) --------------------------------------
# The AdGuard plugin deletes adg.conf on stop and regenerates it from its
# stock template on start — but only if it can find AdGuard's web listener
# within 5 x 1s. After an OOM kill / restart the file is often never
# regenerated, so /adguardhome/ falls through to the GL portal (404) even
# though AdGuard itself keeps filtering. The stock template alone does NOT
# serve the login page at /adguardhome/ (it redirects to the router root),
# so write the working version. Re-run this section after any AdGuard
# restart, OOM event, or firmware update.
cat > /etc/nginx/gl-conf.d/adg.conf <<'EOF'
# AdGuard Home proxy - restored 2026-12-07
# Stock template redirects /adguardhome/ to the router root
location = /adguardhome { return 302 /adguardhome/; }
location ~ ^/adguardhome/ {
    access_by_lua_file /usr/share/gl-ngx/oui-access.lua;
    rewrite ^/adguardhome/$ /login.html break;
    rewrite ^/adguardhome/(.*)$ /$1 break;
    proxy_pass http://[::1]:3000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
location /control/ {
    proxy_pass http://[::1]:3000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
EOF
nginx -t && kill -HUP "$(cat /var/run/nginx.pid)"
# verify: curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1/adguardhome/  # expect 200
# and curl -s -I http://127.0.0.1:3000/ still answers (302). If AdGuard
# was OOM-killed (logread shows "Out of memory: Killed process ... (AdGuardHome)"),
# also check free RAM / filter lists before re-running this section.

# --- verification ----------------------------------------------------------
echo "--- verify ---"
echo "allowed_host : $(uci get oui-httpd.main.allowed_host 2>/dev/null)"
echo "adguardhome  : $(uci show adguardhome 2>/dev/null | grep -E 'enabled|override' | tr '\n' ' ')"
echo "pi5 key      : $(grep -cF "$PI5_PUBKEY" "$AK") match(es) in $AK"
echo "adguardhome/ : $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1/adguardhome/) (want 200, not 404)"
if ps w | grep '[A]dGuardHome' >/dev/null; then
  echo "adguard proc : running"
else
  echo "adguard proc : NOT RUNNING -- check the panel"
fi
echo "Done. If the cert files were also wiped, re-run the deploy from the Pi5:"
echo "  ~/.acme.sh/acme.sh --deploy -d beerswifi.duckdns.org --deploy-hook glrouter"
