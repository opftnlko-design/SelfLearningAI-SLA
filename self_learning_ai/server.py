"""HTTP server + browser UI for SelfLearningAI."""

from __future__ import annotations

import json
import mimetypes
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .brain import SelfLearningAI
from .github_sync import GitHubSync
from .memory import default_path

WEB_DIR = Path(__file__).resolve().parent / "web"
HOST = "127.0.0.1"
PORT = 8765

_ai = SelfLearningAI(autosave=True)
_sync = GitHubSync()


class Handler(BaseHTTPRequestHandler):
    server_version = "SelfLearningAI/1.0"

    def log_message(self, format, *args):  # noqa: A002
        pass  # keep console quiet

    def _send(self, code: int, body: bytes, content_type: str):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length else b""

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            self._serve_file(WEB_DIR / "index.html", "text/html")
            return
        if path.startswith("/static/"):
            self._serve_file(WEB_DIR / path[len("/static/"):], None)
            return
        if path == "/api/stats":
            stats = dict(_ai.stats)
            stats["vocab_words"] = len(_ai.state["vocab"])
            stats["facts_count"] = len(_ai.state["facts"])
            stats["lessons_count"] = len(_ai.state["qa"])
            stats["traits_count"] = len(_ai.state["user"]["traits"])
            self._json({"ok": True, "stats": stats, "name": _ai.name})
            return
        if path == "/api/facts":
            self._json({"ok": True, "facts": list(_ai.state["facts"].values())})
            return
        if path == "/api/lessons":
            self._json({"ok": True, "qa": _ai.state["qa"]})
            return
        if path == "/api/traits":
            self._json({"ok": True, "traits": _ai.state["user"]["traits"]})
            return
        if path == "/api/sync-status":
            configured = _sync.ensure_configured()
            changes = _sync.has_changes() if configured else False
            self._json({"ok": configured, "configured": configured, "has_changes": changes})
            return
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = json.loads(self._read_body() or b"{}")
        except Exception:
            body = {}

        if path == "/api/respond":
            text = body.get("text", "")
            reply = _ai.respond(text)
            _ai.save()
            self._json({"ok": True, "text": reply.text, "kind": reply.kind, "learned": reply.learned, "details": reply.details})
            return
        if path == "/api/teach":
            entry, status = _ai.teach(body.get("question", ""), body.get("answer", ""), source="web")
            _ai.save()
            if entry:
                self._json({"ok": True, "text": f"Learned: \"{body.get('question')}\" => \"{body.get('answer')}\" ({status}).", "kind": "learned", "learned": True, "details": entry})
            else:
                self._json({"ok": False, "text": "Couldn't save that lesson.", "kind": "command"})
            return
        if path == "/api/forget":
            reply = _ai._cmd_forget(body.get("query", ""))  # noqa: SLF001
            self._json({"ok": True, "text": reply.text, "kind": reply.kind, "learned": reply.learned})
            return
        if path == "/api/save":
            _ai.save()
            self._json({"ok": True, "text": f"Memory saved to {_ai.store.path}", "kind": "command"})
            return
        if path == "/api/sync":
            ok, msg = _sync.backup_now()
            self._json({"ok": ok, "text": msg})
            return
        self._send(404, b"not found", "text/plain")

    def _serve_file(self, file_path: Path, content_type: str | None):
        if not file_path.exists() or not file_path.is_file():
            self._send(404, b"not found", "text/plain")
            return
        data = file_path.read_bytes()
        if content_type is None:
            content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self._send(200, data, content_type)

    def _json(self, obj: dict):
        body = json.dumps(obj).encode("utf-8")
        self._send(200, body, "application/json")


def main(open_browser: bool = True) -> None:
    _sync.ensure_configured()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}/"
    print(f"SelfLearningAI browser UI: {url}")
    print("Memory file:", default_path())
    print("Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        _ai.close()
        server.server_close()


if __name__ == "__main__":
    open_browser = "--no-open" not in sys.argv
    main(open_browser=open_browser)
