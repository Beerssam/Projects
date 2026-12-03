#!/bin/bash
# borg-vault-prune.sh -- retention for the tower's Borg vault.
#
# Runs ON Beers-Server. The backup client (main tower) connects in
# append-only mode and cannot delete anything, so pruning is a
# server-side job by design. Runs as root from cron (suggested 04:30
# daily, after the tower's 02:30 backup), doing the actual Borg work
# as the 'borg' user that owns the repo.
#
# Retention: 7 daily / 4 weekly / 6 monthly snapshots. 'borg compact'
# afterwards physically frees chunks no remaining archive references.

set -u
# Cron runs with a minimal PATH that lacks /usr/sbin, where runuser
# lives -- export the full path or the runuser calls below fail with
# "command not found" (bit the first automatic run, Dec 3 2026).
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
REPO=/srv/borg/tower

runuser -u borg -- borg prune \
  --glob-archives 'Home-server-*' \
  --keep-daily 7 \
  --keep-weekly 4 \
  --keep-monthly 6 \
  "$REPO"
runuser -u borg -- borg compact "$REPO"
