#!/bin/bash
# tak_cleanup.sh - purge stale CoT rows from the OpenTAKServer database.
# Runs nightly from root's crontab on the tower (00:00 America/Chicago).
#
# v2 (2026-12-01): the child tables (points, markers, alerts, casevac,
# geochat, rb_lines, video_streams) now have indexes on cot_id, so the
# ON DELETE CASCADE lookups are fast (500-row batch: 55s before, 0.5s after).
# Changes from v1: batch size 20000 -> 5000, retries 10 -> 5, and psql's
# stderr is NO LONGER thrown away (v1 ended the psql call with 2>/dev/null,
# which hid every Postgres error and made the Nov 30 / Dec 1 failures
# undiagnosable). Errors now land in ~/tak_cleanup.log via the cron redirect.
cd /tmp
FEED_TYPES="'a-u-S-X-M','a-n-A-C-F'"
run_batches() {
  local where="$1" total=0 n tries
  while true; do
    tries=0
    while true; do
      n=$(sudo -u postgres psql -d ots -At -v ON_ERROR_STOP=1 -c "WITH d AS (DELETE FROM cot WHERE id IN (SELECT id FROM cot WHERE $where ORDER BY timestamp LIMIT 5000) RETURNING id) SELECT count(*) FROM d;")
      if [ $? -eq 0 ] && [ -n "$n" ]; then break; fi
      tries=$((tries+1))
      if [ $tries -ge 5 ]; then echo "purge FAILED after 5 tries" >&2; echo "$total"; return 1; fi
      sleep 5
    done
    total=$((total + n))
    if [ "$n" -eq 0 ]; then break; fi
    sleep 0.2
  done
  echo "$total"
}
total_feed=$(run_batches "type IN ($FEED_TYPES) AND timestamp < now() - interval '48 hours'")
echo "$(date '+%Y-%m-%d %H:%M:%S') FEED purge: deleted $total_feed feed rows older than 48 hours"
total_old=$(run_batches "timestamp < now() - interval '14 days'")
echo "$(date '+%Y-%m-%d %H:%M:%S') ALL purge: deleted $total_old rows older than 14 days"
sudo -u postgres psql -d ots -c "VACUUM ANALYZE cot;"
