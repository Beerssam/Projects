#!/bin/bash
# fix-testdelay.sh -- corrects the probe patch inside Sam's Dockerfile.
# The first version removed the testDelay() CALL, which left the function
# declared-but-unused, and the TypeScript build treats that as an error
# (TS6133). This version rewrites the inserted build step so it empties
# the function body instead -- the call stays, the probes never run.
# Run inside the cloned repo (after apply-clean-patches.sh). Run once.
set -euo pipefail

[ -f Dockerfile ] || { echo "ERROR: run me inside the cloned repo." >&2; exit 1; }

python3 - <<'SAMPY'
d = open("Dockerfile").read()
if "probes removed" in d:
    print("already fixed -- nothing to do")
else:
    old = (
        r'''assert "\ntestDelay();\n" in t, "testDelay call not found"''' + "\n"
        + r'''t = t.replace("\ntestDelay();\n", "\n/* testDelay disabled: self-hosted build */\n", 1)'''
    )
    new = (
        r'''t2 = re.sub(r"function testDelay\(\) \{.*?\n\}", "function testDelay() { /* self-hosted build: probes removed */ }", t, flags=re.S)''' + "\n"
        + r'''assert t2 != t, "testDelay function not found"''' + "\n"
        + "t = t2"
    )
    assert d.count(old) == 1, "inserted testDelay patch lines not found/unique"
    d = d.replace(old, new)
    open("Dockerfile", "w").write(d)
    print("testDelay patch corrected (empty-body version)")
SAMPY

grep -n 'probes removed' Dockerfile
