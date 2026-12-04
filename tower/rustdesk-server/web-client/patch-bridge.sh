#!/bin/bash
# patch-bridge.sh -- insert the Dart<->JS bridge patch into the web-client
# build. Adds two lines to the Dockerfile right after the localStorage
# bootstrap step: a COPY of bridge-patch.py into the build and a RUN that
# applies it to the cloned client's globals.js in the js-build stage.
# Run inside the pmietlicki clone. Expects bridge-patch.py beside it.
# Works on the stock Dockerfile (corepack fix and seed trims don't matter --
# the anchor is the bootstrap step's grep line, which none of them touch).
set -eu
cd "$(dirname "$0")"
[ -f Dockerfile ] || { echo "ERROR: no Dockerfile here"; exit 1; }
[ -f bridge-patch.py ] || { echo "ERROR: bridge-patch.py not beside this script"; exit 1; }
python3 - <<'PYEOF'
import sys
path = "Dockerfile"
lines = open(path).read().split("\n")
if any("bridge-patch" in l for l in lines):
    sys.exit("ERROR: Dockerfile already mentions bridge-patch -- already applied. Aborting.")
anchors = [i for i, l in enumerate(lines) if "grep -q 'const defaults='" in l]
if len(anchors) != 1:
    sys.exit("ERROR: bootstrap anchor found %d times (expected 1). Aborting." % len(anchors))
i = anchors[0]
inject = ["COPY bridge-patch.py /tmp/bridge-patch.py",
          "RUN python3 /tmp/bridge-patch.py"]
lines[i+1:i+1] = inject
open(path, "w").write("\n".join(lines))
print("bridge patch wired into Dockerfile after line %d" % (i + 1))
PYEOF
echo "--- receipts ---"
grep -n 'bridge-patch' Dockerfile
echo "BRIDGE PATCH WIRED IN"
