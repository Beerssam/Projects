#!/bin/bash
# patch-apiserver-seed.sh -- add the account-server address to the web
# client's localStorage seed, so the page's login tab knows where the
# account server lives (bridge getByName 'api_server' reads the
# 'api-server' key; without a seed it returns '' and login posts
# nowhere). The API server is the tower's own nginx 443 origin --
# the /api/ door there proxies to the localhost-only account
# container, so no new port or CORS surface is involved.
# Run inside the pmietlicki clone AFTER patch-trimmed-seed.sh (this
# script requires its exact 3-value block and aborts on anything else).
set -eu
cd "$(dirname "$0")"
[ -f Dockerfile ] || { echo "ERROR: no Dockerfile here"; exit 1; }
python3 - <<'PYEOF'
import sys
path = "Dockerfile"
text = open(path).read()
if "api-server" in text:
    sys.exit("ERROR: Dockerfile already mentions api-server -- already applied. Aborting.")
anchor = '    "key":"QD1bQSvdwz4NBv56Mg1UDfJef226mqcrkaB5UABD4bQ="\\'
if text.count(anchor) != 1:
    sys.exit("ERROR: trimmed-seed key line found %d times (expected 1) -- run patch-trimmed-seed.sh first. Aborting." % text.count(anchor))
replacement = ('    "key":"QD1bQSvdwz4NBv56Mg1UDfJef226mqcrkaB5UABD4bQ=",\\\n'
               '    "api-server":"https://beershome.ddns.net"\\')
text = text.replace(anchor, replacement)
assert text.count('"api-server"') == 1, "api-server not planted exactly once"
open(path, "w").write(text)
print("api-server seed: planted https://beershome.ddns.net as a 4th default")
PYEOF
echo "--- receipts (expect: api-server 1, beershome 3) ---"
grep -c 'api-server' Dockerfile || true
grep -c 'beershome' Dockerfile || true
echo "API-SERVER SEED APPLIED"
