#!/bin/bash
# patch-trimmed-seed.sh -- trim the web client's localStorage seed to the
# three plain string values only (ID server, relay, key). The stock seed
# also plants two structured values ("peers" and "server_config"); the
# leading theory for the blank Network settings pane and the silent
# Connect hang is that the client chokes reading the planted
# server_config shape. With those keys absent, the client falls back to
# its own internal defaults.
# Run inside the pmietlicki clone, against a STOCK Dockerfile
# (the corepack fix is fine -- it does not touch this block).
set -eu
cd "$(dirname "$0")"
[ -f Dockerfile ] || { echo "ERROR: no Dockerfile here"; exit 1; }
python3 - <<'PYEOF'
import sys
path = "Dockerfile"
text = open(path).read()
if "beershome" in text:
    sys.exit("ERROR: Dockerfile already mentions beershome -- not the stock seed. Aborting.")
lines = text.split("\n")
starts = [i for i, l in enumerate(lines) if "const defaults={" in l]
if len(starts) != 1:
    sys.exit("ERROR: expected exactly 1 'const defaults={' block, found %d. Aborting." % len(starts))
start = starts[0]
end = None
for i in range(start, len(lines)):
    if lines[i].strip() == "};\\":
        end = i
        break
if end is None:
    sys.exit("ERROR: could not find the end of the defaults block. Aborting.")
block = "\n".join(lines[start:end+1])
for needle in ('"server_config"', '"peers"'):
    if needle not in block:
        sys.exit("ERROR: defaults block does not contain %s -- unexpected shape. Aborting." % needle)
new_block = [
    '  const defaults={\\',
    '    "custom-rendezvous-server":"beershome.ddns.net",\\',
    '    "rendezvous-server":"beershome.ddns.net",\\',
    '    "key":"QD1bQSvdwz4NBv56Mg1UDfJef226mqcrkaB5UABD4bQ="\\',
    '  };\\',
]
lines[start:end+1] = new_block
out = "\n".join(lines)
assert "customServers" not in out, "customServers still present after patch"
assert out.count("beershome.ddns.net") == 2, "expected exactly 2 beershome mentions"
open(path, "w").write(out)
print("trimmed seed: replaced defaults lines %d-%d with 3 string values" % (start+1, end+1))
PYEOF
echo "--- receipts (expect: beershome 2, customServers 0) ---"
grep -c 'beershome' Dockerfile || true
grep -c 'customServers' Dockerfile || true
echo "TRIMMED SEED APPLIED"
