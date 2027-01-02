"""The local web app. It listens on this computer only."""
from __future__ import annotations

import io
import json
import os
import pkgutil
import re
import sys
import tempfile
import traceback
import zipfile
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .importers import ImportProblem, import_file
from .store import SOURCES, Store

STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/icon.svg": ("icon.svg", "image/svg+xml")}
MAX_UPLOAD = 4 * 1024 * 1024 * 1024
MAX_BODY = 20 * 1024 * 1024


class BadRequest(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def assistant_config(store: Store) -> dict:
    """What to paste into an assistant's settings to start `throughline mcp`."""
    root = Path(sys.argv[0]).resolve()
    if root.name == "__main__.py":
        root = root.parent
    server = {"command": sys.executable, "args": [str(root), "mcp"]}
    if os.environ.get("THROUGHLINE_HOME"):
        server["env"] = {"THROUGHLINE_HOME": str(store.folder.resolve())}
    return {"mcpServers": {"throughline": server}}


def export_zip(store: Store) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for entry_id in store.all_ids():
            e = store.entry(entry_id)
            if not e:
                continue
            day = datetime.fromtimestamp(e["created_at"], timezone.utc).strftime("%Y-%m-%d")
            slug = re.sub(r"[^\w-]+", "-", e["title"]).strip("-")[:60] or "untitled"
            body = "\n\n".join(p["text"] if e["source"] in ("note", "file")
                               else f"**{'Me' if p['author'] == 'me' else 'AI'}:**\n\n{p['text']}" for p in e["passages"])
            z.writestr(f"{e['source']}/{day}-{slug}-{e['id']}.md", f"# {e['title']}\n\n{body}\n")
    return out.getvalue()


class Handler(BaseHTTPRequestHandler):
    store: Store
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass  # search words would otherwise end up in the terminal's history

    def _send(self, status: int, body: bytes, kind: str, **headers):
        self.send_response(status)
        self.send_header("Content-Type", kind if "zip" in kind else f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200):
        self._send(status, json.dumps(data).encode(), "application/json")

    def _check_caller(self):
        """Keep other websites open in the same browser away from the record."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in ("localhost", "127.0.0.1"):  # a hostile domain pointed at 127.0.0.1
            raise BadRequest("Open this at http://localhost", 403)
        # Another site cannot send this header without permission that is never given.
        if self.command != "GET" and self.headers.get("X-Throughline") != "1":
            raise BadRequest("Not allowed", 403)

    def _length(self, limit: int) -> int:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise BadRequest("Bad Content-Length")
        if length > limit:
            raise BadRequest("That is too large", 413)
        return length

    def _body(self) -> dict:
        try:
            data = json.loads(self.rfile.read(self._length(MAX_BODY)) or b"{}")
        except ValueError as e:
            raise BadRequest("Expected JSON") from e
        if not isinstance(data, dict):
            raise BadRequest("Expected a JSON object")
        return data

    def _run(self):
        try:
            self._check_caller()
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            handler = getattr(self, f"_{self.command.lower()}")
            if handler(url.path, query) is False:
                self._json({"error": "Not found"}, 404)
        except (BadRequest, ImportProblem) as e:
            self.close_connection = True  # part of the body may still be unread
            self._json({"error": str(e)}, getattr(e, "status", 400))
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:
            traceback.print_exc()
            self.close_connection = True
            self._json({"error": "Something went wrong. The terminal window has the details."}, 500)

    do_GET = do_POST = do_DELETE = _run

    @staticmethod
    def _int(query: dict, name: str, default=None):
        try:
            return int(query[name]) if query.get(name) else default
        except ValueError as e:
            raise BadRequest(f"{name} must be a number") from e

    @staticmethod
    def _source(query: dict):
        source = query.get("source")
        if source and source not in SOURCES:
            raise BadRequest("Unknown source")
        return source

    def _get(self, path: str, query: dict):
        if path in STATIC:
            name, kind = STATIC[path]
            return self._send(200, pkgutil.get_data(__package__, f"static/{name}"), kind)
        if path == "/api/search":
            author = query.get("author")
            return self._json(self.store.search(
                query.get("q", ""), source=self._source(query), author=author if author in ("me", "ai") else None,
                after=self._int(query, "after"), before=self._int(query, "before")))
        if path == "/api/recent":
            return self._json(self.store.recent(source=self._source(query), topic=query.get("topic"),
                                                offset=max(0, self._int(query, "offset", 0))))
        if path == "/api/topics":
            return self._json(self.store.topic_map())
        if path == "/api/status":
            return self._json({**self.store.stats(), "folder": str(self.store.folder),
                               "assistants": self.store.assistants_allowed(), "config": assistant_config(self.store)})
        if path == "/api/export":
            return self._send(200, export_zip(self.store), "application/zip",
                              Content_Disposition='attachment; filename="throughline-export.zip"')
        if m := re.fullmatch(r"/api/entries/(\d{1,18})", path):
            entry = self.store.entry(int(m[1]))
            return self._json(entry) if entry else False
        return False

    def _post(self, path: str, query: dict):
        if path == "/api/import":
            return self._import(query)
        body = self._body()
        if path == "/api/notes":
            text = body.get("text")
            if not isinstance(text, str) or not text.strip():
                raise BadRequest("Write something first")
            return self._json({"id": self.store.add_note(text, str(body.get("title") or ""))}, 201)
        if path == "/api/topics/rebuild":
            self.store.rebuild_topics()
            return self._json({})
        if path == "/api/assistants":
            self.store.allow_assistants(body.get("allowed") is True)
            return self._json({"assistants": self.store.assistants_allowed()})
        return False

    def _delete(self, path: str, query: dict):
        if m := re.fullmatch(r"/api/entries/(\d{1,18})", path):
            return self._json({}) if self.store.delete_entry(int(m[1])) else False
        if (m := re.fullmatch(r"/api/sources/(\w+)", path)) and m[1] in SOURCES:
            return self._json({"deleted": self.store.delete_source(m[1])})
        return False

    def _import(self, query: dict):
        name = query.get("name") or ""
        left = self._length(MAX_UPLOAD)
        if not name or not left:
            raise BadRequest("That file is empty")
        # Streamed to disk beside the record: exports with images can be larger than memory.
        handle, temp = tempfile.mkstemp(dir=self.store.folder, prefix="upload-")
        try:
            with os.fdopen(handle, "wb") as f:
                while left:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        raise BadRequest("The upload was cut off")
                    f.write(chunk)
                    left -= len(chunk)
            result = import_file(self.store, Path(temp), name, self._int(query, "modified"))
        finally:
            os.unlink(temp)
        self._json({**result.counts, "skipped": result.skipped, "summary": result.summary()})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows, address reuse would let a second copy share the port silently.
    allow_reuse_address = os.name != "nt"


def make_server(store: Store, port: int) -> Server:
    return Server(("127.0.0.1", port), type("BoundHandler", (Handler,), {"store": store}))
