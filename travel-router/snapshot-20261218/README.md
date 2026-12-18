# GL-MT3000 config snapshot — 2026-12-18 (pre-firmware-update)

Taken Dec 18, 2026 ~07:58 CST before a GL.iNet firmware update
(security fixes: MediaTek mt_wifi WPA2/WPA3, SQL injection in Clients
Management, repeater reconnect). Router was on firmware **4.11.4**
(OpenWrt 21.02-SNAPSHOT r15812+934-46b6ee7ffc, mediatek/mt7981),
up 5d14h. Sam planned to update with **Keep Settings ON**.

## State at snapshot time

- Tailscale device `gl-mt3000`, SSH root via tailnet. ZeroTier
  stopped+disabled (Dec 17). Main AdGuard moved to pi5 (Dec 17);
  router AdGuard **deactivated** (`adguardhome.config.enabled=0`),
  config kept for travel. LAN dnsmasq upstream: pi5 100.80.232.47,
  fallback 76.76.2.2. Cron: 03:55 log ship to beers-server only
  (04:00 AdGuard restart removed).
- beerswifi.duckdns.org panel, `oui-httpd` allowed_host set.
  Cert: certbot on tower, deploy hook pushes to router.
- Memory ~198MB available after AdGuard deactivation; OOM count 6,
  no new kills.

## Files here (sanitized)

UCI configs (dhcp, firewall, network, wireless, system, adguardhome,
oui-httpd, tailscale, dropbear, glconfig, ddns), AdGuardHome
config.yaml, crontab, ship-logs.sh, nginx adg.conf, dropbear
authorized_keys (public keys only). WiFi keys, passwords, tokens,
MACs redacted — this repo is public.

## NOT in GitHub (private backup only)

Full unsanitized backups live on beers-server `~/router-backups/`
(mode 700, files 600):
- `gl-mt3000-sysupgrade-20261218-0758.tar.gz` (467,486 B,
  md5 b2019a821592efe6452bcde17f8b6a11) — `sysupgrade -b`, 177 files,
  includes all /etc/config, AdGuard config, certs/keys as preserved
  by sysupgrade.
- `gl-mt3000-extra-20261218-0758.tar.gz` (3,341 B,
  md5 3cedee69b8a9e648a9ece2224d283081) — crontab, ship-logs.sh,
  Dec 17 adguard-off backups, adg.conf, authorized_keys, router
  log-ship public key.

Excluded from GitHub: WiFi passwords, Tailscale state
(/etc/tailscale/tailscaled.state), dropbear host/private keys,
router id_dropbear private key, TLS private key, any tokens.

## Restore after update

1. If Keep Settings worked: verify panel, Tailscale SSH, dnsmasq
   upstream, cron, adg.conf (807 B known-good; GL may regenerate).
2. If wiped: restore sysupgrade tarball from beers-server
   (`sysupgrade -r` or LuCI restore), then extra tarball files,
   then re-check: oui-httpd allowed_host, adguardhome enabled=0,
   dhcp server list, crontab 03:55 ship-logs, authorized_keys.
3. Travel AdGuard re-enable steps: see memory topic
   travel-router-adguard / bot-comms handover 2026-12-17.
