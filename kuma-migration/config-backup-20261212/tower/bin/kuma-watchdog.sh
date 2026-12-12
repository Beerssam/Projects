#!/bin/bash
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
