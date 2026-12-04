#!/usr/bin/env python3
# bridge-patch.py -- runs INSIDE the web-client Docker build (js-build stage).
# Teaches the bundled v1 JS engine the bridge words the 1.3.2 Flutter UI
# speaks but the engine never learned:
#   getByName('options')          -- without it the Network settings pane
#                                    jsonDecode('')s and renders blank, and
#                                    the mobile ID/Relay dialog never opens
#   setByName('options', ...)     -- the pane's Apply write path
#   setByName('session_add_sync') -- Dart calls this before session_start
#   setByName('session_start')    -- without it Connect is silently ignored
#                                    (zero network traffic, endless spinner)
#   setByName('session_close')    -- alias for the engine's 'close'
# Plus the frame channel: the engine called onRgba(pixels) with ONE
# argument while Dart registered window.onRgba(display, rgba) -- every
# frame landed in the 'display' slot, 'rgba' arrived null, and Dart
# discarded every decoded frame (session connected, white screen).
# Both engine call sites now pass display 0 explicitly.
# The engine's event channel (connection_ready, peer_info, onRgba) already
# matches the Dart side, so these five cases should complete the circuit.
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "/src/rustdesk/flutter/web/js/src/globals.js"

src = open(PATH).read()

if "session_add_sync" in src:
    sys.exit("ERROR: globals.js already contains session_add_sync -- already patched. Aborting.")

anchor_get = """    case 'option':
      return localStorage.getItem(arg);
"""
insert_get = anchor_get + """    case 'options':
      return {
        'custom-rendezvous-server': localStorage.getItem('custom-rendezvous-server') || '',
        'relay-server': localStorage.getItem('relay-server') || '',
        'api-server': localStorage.getItem('api-server') || '',
        'key': localStorage.getItem('key') || '',
      };
"""
if src.count(anchor_get) != 1:
    sys.exit("ERROR: _getByName 'option' anchor found %d times (expected 1). Aborting." % src.count(anchor_get))
src = src.replace(anchor_get, insert_get)

anchor_set = """    case 'connect':
      newConn();
      startConn(value);
      break;
"""
insert_set = """    case 'options': {
      const opts = JSON.parse(value);
      for (const k of ['custom-rendezvous-server', 'relay-server', 'api-server', 'key']) {
        if (opts[k] !== undefined) localStorage.setItem(k, opts[k]);
      }
      break;
    }
    case 'session_add_sync':
      return '';
    case 'session_start': {
      const sid = JSON.parse(value).id;
      newConn();
      startConn(sid);
      break;
    }
    case 'session_close':
      close();
      break;
""" + anchor_set
if src.count(anchor_set) != 1:
    sys.exit("ERROR: setByName 'connect' anchor found %d times (expected 1). Aborting." % src.count(anchor_set))
src = src.replace(anchor_set, insert_set)

# --- frame delivery: the engine calls onRgba(pixels) with ONE argument,
# but Dart registered window.onRgba(display, rgba). The pixels landed in
# the int 'display' slot, 'rgba' arrived null, and the Dart wrapper's
# null check silently discarded every decoded frame (white session page).
for old, new in (
    ("    onRgba(flipPixels);", "    window.onRgba(0, flipPixels);"),
    ("      onRgba(e.data);", "      window.onRgba(0, e.data);"),
):
    if src.count(old) != 1:
        sys.exit("ERROR: onRgba anchor %r found %d times (expected 1). Aborting."
                 % (old, src.count(old)))
    src = src.replace(old, new)

for needle in ("case 'options':", "session_add_sync", "session_start", "session_close", "window.onRgba(0,"):
    if needle not in src:
        sys.exit("ERROR: post-patch check failed, missing: %s" % needle)

open(PATH, "w").write(src)
print("bridge patch applied to globals.js: getByName/setByName now speak options/session_*")
