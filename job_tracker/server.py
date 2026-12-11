"""
Web server for Job Tracker, using only Python's standard library.

`http.server` is enough for a personal, single-user tool: it serves the
static page (HTML/CSS/JS) and a small JSON API that the page calls with
`fetch()`. No Flask/Django, so there is nothing to pip-install.

API endpoints
-------------
GET    /api/data                          everything the UI needs
POST   /api/applications                  {company, role, status, notes}
POST   /api/applications/<id>/status      {status}
DELETE /api/applications/<id>
POST   /api/calls                         {company, caller, notes}
POST   /api/follow-ups                    {company, task, due_date}
POST   /api/follow-ups/<id>/complete
POST   /api/agent                         {command}  <- plain English in,
                                                        action + message out
"""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .agent import JobAgent

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
CONTENT_TYPES = {".html": "text/html; charset=utf-8",
                 ".css": "text/css; charset=utf-8",
                 ".js": "application/javascript; charset=utf-8"}


def make_handler(db):
    """Build a request-handler class bound to one database instance."""
    agent = JobAgent(db)

    class Handler(BaseHTTPRequestHandler):
        # -- helpers ----------------------------------------------------
        def _send_json(self, payload, status=200):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length == 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def _serve_static(self, name):
            # Only ever serve files from the static folder (no ".." tricks).
            path = (STATIC_DIR / name).resolve()
            if STATIC_DIR.resolve() not in path.parents or not path.is_file():
                self._send_json({"error": "not found"}, status=404)
                return
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type",
                             CONTENT_TYPES.get(path.suffix, "text/plain"))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            # Quieter logs: one line per request is plenty.
            print(f"{self.address_string()} {fmt % args}")

        # -- routes -----------------------------------------------------
        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._serve_static("index.html")
            elif self.path.startswith("/static/"):
                self._serve_static(self.path[len("/static/"):])
            elif self.path == "/api/data":
                self._send_json(db.get_all_data())
            else:
                self._send_json({"error": "not found"}, status=404)

        def do_POST(self):
            try:
                data = self._read_json()
                if self.path == "/api/agent":
                    result = agent.handle(data.get("command", ""))
                    self._send_json(result, status=200 if result["ok"] else 422)
                elif self.path == "/api/applications":
                    app = db.create_application(
                        data.get("company", ""), role=data.get("role", ""),
                        status=data.get("status", "Saved"),
                        notes=data.get("notes", ""))
                    self._send_json({"application": app}, status=201)
                elif re.fullmatch(r"/api/applications/\d+/status", self.path):
                    app_id = int(self.path.split("/")[3])
                    app = db.update_application_status(app_id,
                                                       data.get("status", ""))
                    if app is None:
                        self._send_json({"error": "application not found"},
                                        status=404)
                    else:
                        self._send_json({"application": app})
                elif self.path == "/api/calls":
                    call = db.log_call(data.get("company", ""),
                                       caller=data.get("caller", ""),
                                       notes=data.get("notes", ""))
                    self._send_json({"call": call}, status=201)
                elif self.path == "/api/follow-ups":
                    fu = db.create_follow_up(
                        data.get("company", ""),
                        task=data.get("task", "Follow up"),
                        due_date=data.get("due_date") or None)
                    self._send_json({"follow_up": fu}, status=201)
                elif re.fullmatch(r"/api/follow-ups/\d+/complete", self.path):
                    fu_id = int(self.path.split("/")[3])
                    if db.complete_follow_up(fu_id):
                        self._send_json({"ok": True})
                    else:
                        self._send_json({"error": "follow-up not found"},
                                        status=404)
                else:
                    self._send_json({"error": "not found"}, status=404)
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json({"error": str(exc)}, status=400)

        def do_DELETE(self):
            if re.fullmatch(r"/api/applications/\d+", self.path):
                app_id = int(self.path.split("/")[3])
                if db.delete_application(app_id):
                    self._send_json({"ok": True})
                else:
                    self._send_json({"error": "application not found"},
                                    status=404)
            else:
                self._send_json({"error": "not found"}, status=404)

    return Handler


def serve(db, host="127.0.0.1", port=8000):
    server = ThreadingHTTPServer((host, port), make_handler(db))
    print(f"Job Tracker running at http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
