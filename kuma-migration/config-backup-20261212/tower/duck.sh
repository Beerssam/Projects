#!/bin/bash
echo url="https://www.duckdns.org/update?domains=beershome&token=__REDACTED__" | curl -k -o ~/duckdns/duck.log -K -
