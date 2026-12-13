# Travel router snapshot — 2026-12-12 (pre-firmware 4.11.4)

GL-MT3000 (Beryl AX), firmware v4.11.3, OpenWrt 21.02-SNAPSHOT
r15812+934-46b6ee7ffc, kernel 5.4.211, Tailscale 1.106.4
(100.93.248.117 gl-mt3000-travel-router). Collected live via Guacamole
"Travel Router Tailscale" SSH root, secrets redacted.

## Key state
- LAN 192.168.8.1/24, WAN eth0 DHCP, guest 192.168.9.1 disabled,
  iot 192.168.10.1 disabled. SSIDs GL-MT3000-d7f / -5G (psk2, keys redacted).
- dnsmasq: noresolv, server 127.0.0.1#3053 (AdGuard), filter_aaaa,
  rebind_protection 0. Static host meshtastic 192.168.8.204.
- AdGuard Home: /etc/AdGuardHome/config.yaml (see adguard-config.yaml),
  DNS 0.0.0.0:3053, web 0.0.0.0:3000, users [] (no auth),
  upstreams 8.8.8.8 + 9.9.9.9 load_balance, filters: AdGuard DNS,
  AdAway, OISD Small, HaGeZi Multi Normal. uci adguardhome enabled,
  dns_enabled, override_vpn.
- oui-httpd allowed_host = beerswifi.duckdns.org (name-login fix).
- nginx cert CN=beerswifi.duckdns.org exp 2027-02-28, pushed by tower
  certbot deploy hook push-beerswifi.sh. GL nginx reload = SIGHUP master.
- No crontab. ZeroTier interface config remains (ztfca4sztd) though fleet
  is Tailscale-only.

## Post-update restore checklist
1. Verify firmware version + Keep Settings took.
2. uci get oui-httpd.main.allowed_host -> re-add beerswifi.duckdns.org if gone, commit.
3. AdGuard: compare /etc/AdGuardHome/config.yaml to adguard-config.yaml;
   rewrite if regenerated stock; restart adguardhome; test DNS 3053.
4. dnsmasq still points at 127.0.0.1#3053.
5. nginx.cer/key present, cert dates; SIGHUP nginx master if needed.
6. Tailscale status, tailnet DNS still 100.93.248.117.
7. Test beerswifi.duckdns.org admin login by name.

## Addendum Dec 12 2026 (post-4.11.4)
Upgrade kept settings; all 8 checks passed. BUT GL panel AdGuard stats read zero:
adg.conf was MISSING (GL plugin deletes it). Fix (recovery kit apply-fixes.sh
sections 4-5): ensure `include /etc/nginx/gl-conf.d/*.conf;` right after `server {`
in /etc/nginx/conf.d/gl.conf; write adg.conf (807 bytes, copy in this folder) to
/etc/nginx/gl-conf.d/adg.conf; nginx -t && kill -HUP $(cat /var/run/nginx.pid).
Verify /adguardhome/ 200, /adguardhome 302, /control/status 401.
Re-apply after ANY AdGuard restart/OOM/firmware update.
duck.sh fixed Dec 12: beerspi3 removed (was KO-ing all DuckDNS updates);
domains=beershome,beersserver,beersradio,beerswifi,beersphotos -> OK.
