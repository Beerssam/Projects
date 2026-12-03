#!/bin/bash
# fix-corepack.sh -- the packaging's pinned Node image no longer bundles
# corepack, so the build dies at the yarn step: "corepack: not found".
# Prepends an npm install of corepack to that one build step.
# v2: the install needs --force -- the Node image already ships a yarn
# file at /usr/local/bin/yarn and npm refuses to overwrite it (EEXIST).
# Run inside the cloned repo, after apply-clean-patches.sh, before build.
# Handles both the pristine Dockerfile and the v1-patched one.
set -euo pipefail

[ -f Dockerfile ] || { echo "ERROR: run me inside the cloned repo." >&2; exit 1; }

python3 - <<'SAMPY'
d = open("Dockerfile").read()
new = "    npm install -g --force corepack && corepack enable && \\"
if "npm install -g --force corepack" in d:
    print("already fixed (v2) -- nothing to do")
elif "npm install -g corepack" in d:
    old = "    npm install -g corepack && corepack enable && \\"
    assert d.count(old) == 1, "v1 fix line not found/unique"
    d = d.replace(old, new)
    open("Dockerfile", "w").write(d)
    print("corepack fix upgraded to v2 (--force)")
else:
    old = "    corepack enable && \\"
    assert d.count(old) == 1, "corepack anchor not found/unique"
    d = d.replace(old, new)
    open("Dockerfile", "w").write(d)
    print("corepack fix applied (v2)")
SAMPY

grep -n 'corepack enable' Dockerfile
