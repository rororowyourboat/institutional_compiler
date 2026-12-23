"""Local read-only site plus bounded, stateless compilation endpoints."""

import argparse
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from .builder import simulate_graph
from .model import CHOICES, DEFAULTS, FIELDS, OPTIONAL, simulate

SITE = Path(__file__).resolve().parents[1] / "site"
ASSETS = {
    "sysml.js": "text/javascript",
    "sysml.css": "text/css",
    "builder.js": "text/javascript",
    "builder.css": "text/css",
    "index.html": "text/html",
    "examples.js": "text/javascript",
    "app.js": "text/javascript",
    "sandbox.js": "text/javascript",
    "style.css": "text/css",
    "sandbox.css": "text/css",
}
engine = Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, kind="application/json"):
        if kind == "application/json":
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/model":
            self.reply(
                200,
                dict(defaults=DEFAULTS, fields=FIELDS, optional=sorted(OPTIONAL), choices=CHOICES),
            )
            return
        name = "index.html" if path == "/" else path[1:]
        if name not in ASSETS or not (SITE / name).is_file():
            self.send_error(404)
            return
        self.reply(200, (SITE / name).read_bytes(), ASSETS[name])

    def do_POST(self):
        builder = self.path == "/api/build"
        if not builder and self.path != "/api/simulate":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= (65536 if builder else 4096):
                self.send_error(413)
                return
            data = json.loads(self.rfile.read(length))
            with engine:
                result = simulate_graph(data) if builder else simulate(data)
        except (ValueError, RecursionError) as exc:
            self.reply(400, dict(error=str(exc)))
        except Exception:
            logging.exception("Sandbox compilation failed")
            self.reply(
                500, dict(error="Compilation failed. Check the OpenSysML service and retry.")
            )
        else:
            self.reply(200, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", default=3000, type=int)
    args = parser.parse_args()
    ThreadingHTTPServer((args.bind, args.port), Handler).serve_forever()
