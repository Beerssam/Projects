#!/bin/bash
# patch-fallback-server.sh -- compile Sam's server + key into the web client's
# own fallback list, so the client uses beershome.ddns.net even when the
# localStorage seed is absent or gets overwritten.
#
# Run ONCE, inside the cloned repo, AFTER apply-clean-patches.sh
# (and after fix-testdelay.sh if you used it -- works with either):
#   cd ~/rustdesk-web-client && bash patch-fallback-server.sh
#
# What it does: extends the clean-patch build step that apply-clean-patches.sh
# inserted into the Dockerfile, so that mid-build it also edits
# /src/rustdesk/flutter/web/js/src/connection.ts (MonsieurBiche/rustdesk-web-client,
# branch fix-build, pinned commit 525b5e561faf824850c71500adf463e4e0a504d4):
#   1. HOSTS = ["rs-sg...", "rs-cn...", "rs-us..."] -> ["beershome.ddns.net"]
#      (connection.ts lines 9-16; with no stored value, HOST defaults to
#      HOSTS[0], and getDefaultUri() falls back to HOST when the
#      custom-rendezvous-server key is empty)
#   2. RS_PK (RustDesk's public key) -> Sam's hbbs public key
#      (secure() verifies with localStorage "key" || RS_PK, so a missing seed
#      would otherwise verify against the wrong key)
#
# The localStorage seed from apply-clean-patches.sh stays in place -- this is
# belt and braces, not a replacement. If the seed IS present, getDefaultUri()
# already uses it and this patch changes nothing; it only covers the
# seed-absent / seed-overwritten cases.
#
# Every edit is anchored and asserted. If the upstream files have changed
# shape, the script stops loudly instead of guessing. Running it twice is
# safe: the second run reports already-patched and changes nothing.
set -euo pipefail

[ -f Dockerfile ] || {
  echo "ERROR: run me inside the cloned repo." >&2
  exit 1
}

if grep -q 'Fallback: compile Sam' Dockerfile; then
  echo "already patched -- nothing to do"
  exit 0
fi

python3 - <<'SAMPY'
SERVER = "beershome.ddns.net"
KEY = "QD1bQSvdwz4NBv56Mg1UDfJef226mqcrkaB5UABD4bQ="
RS_PK_PUBLIC = "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw="

d = open("Dockerfile").read()

anchor = 'open(c, "w").write(t)'
assert d.count(anchor) == 1, "connection.ts write anchor not found/unique -- run apply-clean-patches.sh first"

fallback = r'''# Fallback: compile Sam's server + key in as the defaults (seed-independent)
m = re.search(r"const HOSTS = \[.*?\];", t, flags=re.S)
assert m, "HOSTS block not found"
assert t.count(m.group(0)) == 1, "HOSTS block not unique"
t = t.replace(m.group(0), 'const HOSTS = [\n"__SERVER__",\n];')
old_pk = 'const RS_PK = "__RS_PK_PUBLIC__";'
assert t.count(old_pk) == 1, "RS_PK not found/unique"
t = t.replace(old_pk, 'const RS_PK = "__KEY__";')
'''
fallback = (fallback
            .replace("__SERVER__", SERVER)
            .replace("__KEY__", KEY)
            .replace("__RS_PK_PUBLIC__", RS_PK_PUBLIC))

d = d.replace(anchor, fallback + anchor)
open("Dockerfile", "w").write(d)
print("fallback patch inserted into Dockerfile clean-patch step")
SAMPY

echo
echo "Receipts:"
grep -c 'Fallback: compile Sam' Dockerfile | sed 's/^/  fallback marker present (expect 1): /'
grep -c 'beershome.ddns.net' Dockerfile | sed 's/^/  server mentions in Dockerfile (expect 3: 2 seed + 1 fallback): /'
echo
echo "FALLBACK PATCH APPLIED -- ready for: docker compose build"
