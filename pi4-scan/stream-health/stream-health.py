#!/usr/bin/env python3
"""stream-health.py - per-stream health endpoint for Uptime Kuma (Pi4-Scan).

Serves /stream1, /stream2, /stream3 on port 8899. Each answers 200 only
when BOTH are true:
  - the ALSA card (STREAM1/2/3) is present in /proc/asound/cards
  - the matching Icecast mount (streamN.mp3) has a connected source
Anything else answers 503 with the reason in the body. "/" gives a summary.

Built Dec 1 2026 after the Nov 30 stream-3 outage: a card-only check would
have missed darkice going hollow (process alive, stream dead), and a
stream-only check is the superset that also catches encoder death. This
checks both layers. Stdlib only; run by stream-health.service.
"""
import json
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8899
STREAMS = {
    "/stream1": ("STREAM1", "stream1.mp3"),
    "/stream2": ("STREAM2", "stream2.mp3"),
    "/stream3": ("STREAM3", "stream3.mp3"),
}
ICECAST_JSON = "http://127.0.0.1:8000/status-json.xsl"
_cache = {"t": 0.0, "mounts": set()}


def cards_text():
    try:
        with open("/proc/asound/cards") as f:
            return f.read()
    except OSError:
        return ""


def live_mounts():
    now = time.time()
    if now - _cache["t"] < 10:
        return _cache["mounts"]
    found = set()
    try:
        with urllib.request.urlopen(ICECAST_JSON, timeout=4) as r:
            data = json.load(r)
        src = data.get("icestats", {}).get("source", [])
        if isinstance(src, dict):
            src = [src]
        for s in src:
            found.add(s.get("listenurl", "").rsplit("/", 1)[-1])
    except Exception:
        found = set()
    _cache["t"] = now
    _cache["mounts"] = found
    return found


def stream_ok(card, mount):
    return card in cards_text() and mount in live_mounts()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in STREAMS:
            card, mount = STREAMS[self.path]
            card_ok = card in cards_text()
            mount_ok = mount in live_mounts()
            if card_ok and mount_ok:
                self.reply(200, f"OK {card} present, {mount} connected\n")
            else:
                why = []
                if not card_ok:
                    why.append(f"{card} card MISSING")
                if not mount_ok:
                    why.append(f"{mount} NOT connected")
                self.reply(503, "DOWN " + "; ".join(why) + "\n")
        elif self.path == "/":
            lines = [
                f"{path}: {'OK' if stream_ok(card, mount) else 'DOWN'}"
                for path, (card, mount) in sorted(STREAMS.items())
            ]
            self.reply(200, "\n".join(lines) + "\n")
        else:
            self.reply(404, "unknown path\n")

    def reply(self, code, body):
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
