#!/usr/bin/env python3
# Serves one very slow empty stylesheet on 127.0.0.1:8899.
# adsb_frame.html links it so the page's load event waits ~8 seconds,
# giving the dashboard map time to be found and fitted before headless
# Chromium takes its screenshot. Started and stopped by adsb_snapshot.sh.
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(8)
        body = b"/* delayed */\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/css")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


HTTPServer(("127.0.0.1", 8899), Handler).serve_forever()
