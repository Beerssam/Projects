#!/bin/bash
# patch-canvaskit.sh -- capture the two hand-applied Dockerfile edits
# from Dec 4 2026 as a repeatable script, so the repo can reproduce
# the live web-client build exactly:
#   1. Force the CanvasKit renderer:
#      flutter build web --release  ->  + --web-renderer canvaskit
#      (the "auto" renderer picks the HTML renderer on mobile
#      browsers, whose blob-URL image path drops decoded frames).
#   2. Publish the standalone engine test page as v1.html (the last
#      flutter-build step): build/web/v1.html loads js/dist/index.js
#      with a relative src.
# Run inside the pmietlicki clone. Guards abort if either edit is
# already present.
set -eu
cd "$(dirname "$0")"
[ -f Dockerfile ] || { echo "ERROR: no Dockerfile here"; exit 1; }
python3 - <<'PYEOF'
import sys
path = "Dockerfile"
text = open(path).read()
if "--web-renderer canvaskit" in text:
    sys.exit("ERROR: canvaskit flag already present. Aborting.")
if "v1.html" in text:
    sys.exit("ERROR: v1.html step already present. Aborting.")
anchor = "flutter build web --release && \\"
if text.count(anchor) != 1:
    sys.exit("ERROR: flutter build anchor found %d times (expected 1). Aborting." % text.count(anchor))
text = text.replace(anchor, "flutter build web --release --web-renderer canvaskit && \\")
lines = text.split("\n")
finals = [i for i, l in enumerate(lines) if l.startswith("FROM nginx:alpine") and "AS final" in l]
if len(finals) != 1:
    sys.exit("ERROR: expected exactly 1 final-stage FROM, found %d. Aborting." % len(finals))
step = "RUN sed 's#src=\"/index.js\"#src=\"js/dist/index.js\"#' build/web/js/dist/index.html > build/web/v1.html"
lines.insert(finals[0], step)
lines.insert(finals[0], "")
out = "\n".join(lines)
assert out.count("--web-renderer canvaskit") == 1
assert out.count("v1.html") == 1
open(path, "w").write(out)
print("canvaskit + v1.html edits applied")
PYEOF
echo "--- receipts (expect: canvaskit 1, v1.html 1) ---"
grep -c 'canvaskit' Dockerfile || true
grep -c 'v1.html' Dockerfile || true
echo "CANVASKIT PATCH APPLIED"
