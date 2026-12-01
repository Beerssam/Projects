#!/usr/bin/env python3
"""patch_hub_38flash.py - AllStar AI Hub: Dec 1 2026 rung-1 swap (Dec 1 2026)

gemini-2.5-flash is deprecated; from Dec 1, 2026 Google auto-routes it to
gemini-3.5-flash-lite, so rung 1 and rung 2 would be the same model sharing
one quota bucket and the cascade's smart-first rung would be gone.
Swap rung 1 to gemini-3.8-flash (verified real model ID, Dec 1 2026;
legacy generateContent endpoint supported), keeping the 20/day cap.
The cap is display-only - the router learns real exhaustion from 429s,
so an unconfirmed free-tier number cannot break routing.

One-line change in CASCADE_MODELS in /home/asl/ai_orchestrator.py. The
state file picks the new model up automatically on the next question
(_load_state setdefaults every rung); no dashboard edit needed, the
GEMINI POOL panel reads ai_model_state.json.

Do this before the hub's first question of the day if you can: a question
asked first on the old rung would burn the shared 3.5-lite bucket from the
top. If one already went out, no harm - just swap now.

Safety: anchor must match exactly once or the patch aborts with no
changes. A timestamped backup is written first; result must py_compile.

Run with:  sudo python3 patch_hub_38flash.py
Then:      sudo systemctl restart ai_orchestrator
Verify:    ask one question; cat /home/asl/ai_model_state.json should show
           "current_model": "gemini-3.8-flash" and the dashboard GEMINI POOL
           panel should list 3.8-flash as ACTIVE.
Rollback: copy the backup back over ai_orchestrator.py and restart.
"""
import py_compile
import shutil
import sys
import time

PATH = "/home/asl/ai_orchestrator.py"

with open(PATH) as f:
    src = f.read()

old = '    ("gemini-2.5-flash", 20),'
new = '    ("gemini-3.8-flash", 20),'

n = src.count(old)
if n != 1:
    print(f"ABORT: anchor found {n} times (need exactly 1). No changes made.")
    sys.exit(1)

backup = f"{PATH}.bak-{time.strftime('%Y%m%d-%H%M%S')}-38flash"
shutil.copy2(PATH, backup)

src = src.replace(old, new)

with open(PATH, "w") as f:
    f.write(src)

py_compile.compile(PATH, doraise=True)
print("PATCH OK. Rung 1 is now gemini-3.8-flash (20/day).")
print(f"Backup: {backup}")
print("Now restart: sudo systemctl restart ai_orchestrator")
