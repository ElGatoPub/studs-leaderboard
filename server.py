"""Studs leaderboard server. No dependencies: just `python server.py`.

Environment variables:
  EVENT_KEY  shared password the streamers' scripts must send (default: changeme)
  PORT       port to listen on (default: 8000; hosts like Render set this for you)
"""
import json, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
KEY = os.environ.get("EVENT_KEY", "changeme")
PORT = int(os.environ.get("PORT", "8000"))
DATA = HERE / "scores.json"
lock = threading.Lock()

try:
    scores = json.loads(DATA.read_text())
except Exception:
    scores = {}  # {name: {"1": {...}, "2": {...}}}


def save():
    try:
        DATA.write_text(json.dumps(scores))
    except Exception:
        pass  # saving is best effort; each script re-sends its totals anyway


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/overlay", "/overlay.html"):
            self.reply(200, (HERE / "overlay.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/scores":
            with lock:
                self.reply(200, {"now": time.time(), "streamers": scores})
        elif path == "/health":
            self.reply(200, {"ok": True})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path.split("?")[0] != "/update":
            return self.reply(404, {"error": "not found"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > 10_000:
                raise ValueError("too big")
            msg = json.loads(self.rfile.read(size))
            if msg.get("key") != KEY:
                return self.reply(403, {"error": "wrong event key"})
            name = str(msg["name"]).strip()[:30]
            day = str(msg["day"])
            if not name or day not in ("1", "2"):
                raise ValueError("bad name or day")
            entry = {
                "gained": max(0, int(msg["gained"])),
                "current": int(msg.get("current") or 0),
                "done": bool(msg.get("done", False)),
                "updated": time.time(),
            }
        except Exception as e:
            return self.reply(400, {"error": str(e)})
        with lock:
            scores.setdefault(name, {})[day] = entry
            save()
        self.reply(200, {"ok": True})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Leaderboard running on port {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
