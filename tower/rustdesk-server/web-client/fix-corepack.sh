#!/bin/bash
# fix-corepack.sh -- the packaging's pinned Node image no longer bundles
# corepack, so the build dies at the yarn step: "corepack: not found".
# Prepends an npm install of corepack to that one build step.
# Run inside the cloned repo, after apply-clean-patches.sh, before build.
set -euo pipefail

[ -f Dockerfile ] || { echo "ERROR: run me inside the cloned repo." >&2; exit 1; }

python3 - <<'SAMPY'
d = open("Dockerfile").read()
if "npm install -g corepack" in d:
    print("already fixed -- nothing to do")
else:
    old = "    corepack enable && \\"
    assert d.count(old) == 1, "corepack anchor not found/unique"
    d = d.replace(old, "    npm install -g corepack && corepack enable && \\")
    open("Dockerfile", "w").write(d)
    print("corepack fix applied")
SAMPY

grep -n 'corepack enable' Dockerfile
