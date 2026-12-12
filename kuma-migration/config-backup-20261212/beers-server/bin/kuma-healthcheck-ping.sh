#!/bin/sh
# Ping healthchecks.io only if local Kuma answers; silence = alarm.
if curl -fsS -m 10 -o /dev/null http://127.0.0.1:3001/; then
    curl -fsS -m 10 --retry 3 -o /dev/null https://hc-ping.com/__REDACTED__
fi
