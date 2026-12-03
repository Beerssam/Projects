#!/bin/bash
# apply-clean-patches.sh -- Sam's clean-build patches for the community
# RustDesk web client packaging (pmietlicki/docker-rustdesk-web-client).
#
# Run ONCE, inside the cloned repo, BEFORE `docker compose build`:
#   cd ~/rustdesk-web-client && bash apply-clean-patches.sh
#
# What it does:
#   1. Bakes Sam's server + public key into the defaults the build seeds
#      into the client's localStorage (fresh browsers then need only the
#      remote ID + the tower's RustDesk password).
#   2. Inserts one extra build step into the Dockerfile that, mid-build:
#        - strips the Firebase Analytics block out of the served page
#        - disables the testDelay() probes of RustDesk's public servers
#   3. Binds the published web port to localhost only (127.0.0.1:5000).
#   4. Lets the container reach the tower's own hbbs/hbbr (host-gateway).
#   5. Creates .env pointing the container's proxy at the tower itself.
#
# Every edit is anchored and asserted. If the upstream files have changed
# shape, the script stops loudly instead of guessing.
set -euo pipefail

[ -f Dockerfile ] && [ -f docker-compose.yml ] || {
  echo "ERROR: run me inside the cloned docker-rustdesk-web-client repo." >&2
  exit 1
}

python3 - <<'SAMPY'
SERVER = "beershome.ddns.net"
KEY = "QD1bQSvdwz4NBv56Mg1UDfJef226mqcrkaB5UABD4bQ="

# ---------- 1) Dockerfile: bake-in + inserted clean-patch build step ------
d = open("Dockerfile").read()

# The seeded defaults live inside the build's sed injection block.
bake = [
    ('"custom-rendezvous-server":"",',
     '"custom-rendezvous-server":"' + SERVER + '",'),
    ('"rendezvous-server":"",',
     '"rendezvous-server":"' + SERVER + '",'),
    ('"key":"",',
     '"key":"' + KEY + '",'),
]
for old, new in bake:
    assert d.count(old) == 1, "bake-in anchor not unique/found: " + old
    d = d.replace(old, new)

anchor = "    grep -q 'const defaults=' \"$HTML\""
assert d.count(anchor) == 1, "bootstrap anchor not found"
step = anchor + """

# ----- Sam clean patches: no Firebase analytics, no public-server probes --
RUN python3 - <<'PYEOF'
import re
p = "/src/rustdesk/flutter/web/index.html"
s = open(p).read()
s2 = re.sub(r'<script src="libs/firebase-app\\.js.*?</script>\\s*<script src="libs/firebase-analytics\\.js.*?</script>\\s*<script>.*?firebase\\.analytics\\(\\);.*?</script>', '', s, flags=re.S)
assert s2 != s and "firebase" not in s2.lower(), "firebase strip failed"
open(p, "w").write(s2)
c = "/src/rustdesk/flutter/web/js/src/connection.ts"
t = open(c).read()
t2 = re.sub(r"function testDelay\\(\\) \\{.*?\\n\\}", "function testDelay() { /* self-hosted build: probes removed */ }", t, flags=re.S)
assert t2 != t, "testDelay function not found"
t = t2
open(c, "w").write(t)
print("clean patches applied")
PYEOF
"""
d = d.replace(anchor, step)
open("Dockerfile", "w").write(d)
print("Dockerfile: bake-in + clean-patch step OK")

# ---------- 2) docker-compose.yml: localhost bind + host-gateway ----------
c = open("docker-compose.yml").read()

old_port = '"${WEB_PORT:-5000}:80"'
assert c.count(old_port) == 1, "compose port anchor not found"
c = c.replace(old_port, '"127.0.0.1:${WEB_PORT:-5000}:80"')

anchor2 = '      PROTO: "${PROTO:-http}"'
assert c.count(anchor2) == 1, "compose env anchor not found"
c = c.replace(anchor2, anchor2 + '\n    extra_hosts:\n      - "host.docker.internal:host-gateway"')
open("docker-compose.yml", "w").write(c)
print("docker-compose.yml: localhost bind + host-gateway OK")
SAMPY

# ---------- 3) .env --------------------------------------------------------
cp config-examples.env .env
sed -i 's/^BACKEND_HOST=.*/BACKEND_HOST=host.docker.internal/' .env

echo
echo "Receipts:"
grep -c 'beershome.ddns.net' Dockerfile | sed 's/^/  server baked into Dockerfile (expect 2): /'
grep -q 'firebase strip failed' Dockerfile && echo "  clean-patch step present in Dockerfile: yes"
grep -q '127.0.0.1:\${WEB_PORT' docker-compose.yml && echo "  localhost-only port bind: yes"
grep -q 'host.docker.internal:host-gateway' docker-compose.yml && echo "  host-gateway entry: yes"
grep '^BACKEND_HOST=' .env | sed 's/^/  .env /'
echo
echo "ALL PATCHES APPLIED -- ready for: docker compose build"
