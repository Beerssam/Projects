#!/bin/bash
# borg-backup.sh -- nightly backup of Home-server (the main tower) to the
# Borg vault on Beers-Server (192.168.1.142), repo /srv/borg/tower.
#
# The tower's SSH key is restricted on Beers-Server to
# "borg serve --append-only": this script can create archives but can
# never delete or alter existing ones. Retention/pruning therefore
# lives on Beers-Server itself (borg-vault-prune.sh).
#
# Encryption: none (Sam's decision, Dec 2 2026 -- LAN vault, simple
# bare-drive recovery preferred).
#
# Runs as root from cron. Suggested schedule: 02:30 daily, log to
# /var/log/borg-backup.log.

set -u
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export BORG_REPO='borg@192.168.1.142:/srv/borg/tower'
export BORG_RSH='ssh -i /root/.ssh/borg-backup'

DUMP_DIR=/var/backups/borg-dumps
mkdir -p "$DUMP_DIR"
chmod 700 "$DUMP_DIR"

echo "=== $(date '+%F %T') backup starting ==="

# --- 1. Database dumps: consistent snapshots taken before the file pass ---
# OpenTAK (system Postgres, database 'ots')
runuser -u postgres -- pg_dump ots > "$DUMP_DIR/ots.sql" \
  || echo "WARN: ots pg_dump failed"
# Immich (Docker Postgres, database 'immich')
docker exec immich-postgres pg_dump -U postgres immich > "$DUMP_DIR/immich.sql" \
  || echo "WARN: immich pg_dump failed"
# Guacamole (Docker Postgres, database 'guacamole_db')
docker exec guacamole-db-1 pg_dump -U guacamole_user guacamole_db > "$DUMP_DIR/guacamole.sql" \
  || echo "WARN: guacamole pg_dump failed"
# Nextcloud (SQLite file inside the data dir; .backup = consistent copy
# while Nextcloud keeps running)
NC_DB=$(ls /mnt/nextcloud_data/*.db 2>/dev/null | head -1)
if [ -n "$NC_DB" ]; then
  sqlite3 "$NC_DB" ".backup $DUMP_DIR/nextcloud.sqlite3" \
    || echo "WARN: nextcloud sqlite backup failed"
else
  echo "WARN: no Nextcloud .db file found under /mnt/nextcloud_data"
fi

# --- 2. File backup ---
# Covered: system config (/etc), web roots (/var/www), local scripts
# (/usr/local/bin), all crontabs (/var/spool/cron), the dumps above,
# home (Immich library + pgdata EXCLUDED below -- the dump covers the
# database; Nextcloud config/apps; Guacamole compose; ots config and
# scripts), and the Nextcloud data dir (generated previews excluded --
# they regenerate).
# NOT covered, by design: Docker images and the Nextcloud app-code
# volume (reinstallable), Immich model cache and Redis (re-download /
# ephemeral).
borg create \
  --stats \
  --compression zstd,3 \
  --exclude '/home/sbeers/immich/pgdata' \
  --exclude 'sh:/mnt/nextcloud_data/appdata_*/preview' \
  --exclude '/home/sbeers/.cache' \
  ::'{hostname}-{now:%Y-%m-%dT%H:%M}' \
  /etc \
  /var/www \
  /usr/local/bin \
  /var/spool/cron \
  /var/backups/borg-dumps \
  /home/sbeers \
  /mnt/nextcloud_data

rc=$?
echo "=== $(date '+%F %T') backup finished, borg exit code $rc ==="
exit $rc
