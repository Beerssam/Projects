# Config backup — 2026-12-12

Collected live from tower (Home-server) and Beers-Server after the Kuma
Pi3 -> Beers-Server migration, healthchecks.io dead-man's switches, and
certbot hook fix. Secrets redacted as __REDACTED__ (healthchecks ping
UUIDs, DuckDNS token, Telegram chat id). Restore: put files back at the
paths named below, re-fill redacted values from the machines / vault.

## Tower
- tower/nginx/hub-ports -> /etc/nginx/sites-available/hub-ports
  (9443/9091/816/8180/8181/3000 internal proxies, LAN+Tailscale binds)
- tower/nginx/beersserver.duckdns.org -> /etc/nginx/sites-available/
- tower/bin/kuma-watchdog.sh -> ~/bin/ (cron */5, Telegram on transition)
- tower/bin/tower-healthcheck-ping.sh -> ~/bin/ (cron * * * * *)
- tower/certbot-hooks/{pre,post,deploy}/ -> /etc/letsencrypt/renewal-hooks/
  NOTE: never leave .bak files inside renewal-hooks dirs; certbot executes
  every file there.
- tower/crontab.txt, tower/duck.sh (token redacted)

## Beers-Server
- beers-server/bin/kuma-healthcheck-ping.sh -> ~/bin/ (cron */5)
- beers-server/crontab.txt
- beers-server/kuma-container.txt (docker inspect summary)
  Image louislam/uptime-kuma:1.23.17, data /home/sbeers/uptime-kuma-data

## Discrepancies vs notes at collection time
- post/start-services.sh on disk starts opentakserver + eud_handler_ssl and
  reloads nginx (no nginx -t / restart).
- Tower healthcheck cron is every minute, not */5.
- Kuma container has no --add-host pins; ExtraHosts only host-gateway.
- duck.sh updates only beershome domain.
