"""Local HTTP interface for the assistant tools."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

import actions
import faqs
import scheduling
import tools  # Register the student tools.
from core import TOOLS, State, ToolError, call, unique_object


class Handler(BaseHTTPRequestHandler):
    def send_json(self, value, status=200):
        data = json.dumps(value, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if urlsplit(self.path).path == "/tools":
            self.send_json([spec for spec, _ in TOOLS.values()])
        else:
            self.unknown()

    def unknown(self):
        self.send_json({"ok": False, "error": {"code": "not_found", "message": "Unknown route."}}, 404)

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            if path == "/reset":
                self.server.state.reset()
                data = {}
            elif path.startswith("/tools/"):
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 1024 * 1024:
                    raise ToolError("Supply a JSON request up to 1 MiB.")
                body = json.loads(self.rfile.read(length), object_pairs_hook=unique_object)
                data = call(self.server.state, path.removeprefix("/tools/"), body)
            else:
                return self.unknown()
        except (ValueError, RecursionError):
            self.send_json({"ok": False, "error": {"code": "invalid_request", "message": "Invalid JSON."}})
        except ToolError as exc:
            self.send_json({"ok": False, "error": exc.error})
        else:
            self.send_json({"ok": True, "data": data})


def make_server(port, state):
    server = HTTPServer(("127.0.0.1", port), Handler)
    server.state = state
    return server


if __name__ == "__main__":
    with make_server(int(os.getenv("PORT", "8000")), State()) as server:
        print(f"Listening at http://127.0.0.1:{server.server_port}")
        server.serve_forever()
