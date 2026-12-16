#!/usr/bin/env python3
"""patch_hub_json_retry.py - AI hub: retry malformed Gemini JSON once,
then speak a fallback instead of silence (Dec 15 2026).

On-air miss Dec 15 20:48 CST: "Who made you?" reached Gemini, reply
came back truncated/malformed ('{"transcript'), JSON GUARD dropped it,
process_audio returned None, caller speaks nothing. Sam heard silence.

Fix, both malformed paths in process_audio:
1. except json.JSONDecodeError: _clean_reply_text(raw_text) is None
2. parsed reply itself cleans to None
First time: log JSON RETRY, cycle key, continue loop (one retry,
counts against existing per-model attempt cap of 2).
Second time: return spoken fallback line so caller TTS speaks it.

Safety: anchors exactly once or abort unchanged; compile in memory
before writing; timestamped backup; py_compile after.
Run: sudo python3 patch_hub_json_retry.py
Then: sudo systemctl restart ai_orchestrator.service
Rollback: copy backup over ai_orchestrator.py, restart service.
"""
import py_compile, shutil, sys, time
PATH="/home/asl/ai_orchestrator.py"
src=open(PATH).read()
if "JSON RETRY" in src:
    print("ABORT: already applied. No changes."); sys.exit(1)
edits=[
 ("    _empty_retried = False\n",
  "    _empty_retried = False\n    _json_retried = False\n"),
 ("""                return _clean_reply_text(ai_reply)
            except json.JSONDecodeError:
                return _clean_reply_text(raw_text)""",
  """                _cleaned_reply = _clean_reply_text(ai_reply)
                if _cleaned_reply:
                    return _cleaned_reply
                if not _json_retried:
                    _json_retried = True
                    ts_log("JSON RETRY", "Malformed Gemini reply; retrying once with next key.")
                    global_state["current_key_idx"] = (active_idx + 1) % len(GEMINI_KEYS)
                    continue
                ts_log("JSON FALLBACK", "Malformed Gemini reply twice; speaking fallback.")
                return "Apologies, sir. I garbled that reply. Please say again."
            except json.JSONDecodeError:
                _cleaned_raw = _clean_reply_text(raw_text)
                if _cleaned_raw:
                    return _cleaned_raw
                if not _json_retried:
                    _json_retried = True
                    ts_log("JSON RETRY", "Malformed Gemini reply; retrying once with next key.")
                    global_state["current_key_idx"] = (active_idx + 1) % len(GEMINI_KEYS)
                    continue
                ts_log("JSON FALLBACK", "Malformed Gemini reply twice; speaking fallback.")
                return "Apologies, sir. I garbled that reply. Please say again."
"""),
]
for old,new in edits:
    n=src.count(old)
    if n!=1:
        print(f"ABORT: anchor found {n} times (need 1): {old[:60]!r}. No changes."); sys.exit(1)
    src=src.replace(old,new)
compile(src,PATH,"exec")
backup=f"{PATH}.bak-{time.strftime('%Y%m%d-%H%M%S')}-jsonretry"
shutil.copy2(PATH,backup)
open(PATH,"w").write(src)
py_compile.compile(PATH,doraise=True)
print(f"PATCH OK. Backup: {backup}")
print("Now restart: sudo systemctl restart ai_orchestrator.service")
