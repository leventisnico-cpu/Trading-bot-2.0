from __future__ import annotations

import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__
from .importers import ImportProblem, import_file
from .store import Store


def data_dir() -> Path:
    return Path(os.environ.get("THROUGHLINE_HOME") or Path.home() / ".throughline")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="throughline", description="A private, searchable memory of your chats and notes.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command")
    serve = sub.add_parser("serve", help="open the app (the default)")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--no-browser", action="store_true")
    add = sub.add_parser("import", help="import exports or notes from the command line")
    add.add_argument("files", nargs="+")
    sub.add_parser("mcp", help="serve your memory to an AI assistant (started by the assistant)")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    store = Store(data_dir())
    if args.command == "mcp":
        from .mcp import run
        return run(store)
    if args.command == "import":
        failed = False
        for name in args.files:
            try:
                print(f"{name}: {import_file(store, Path(name), name).summary()}")
            except (ImportProblem, OSError) as e:
                failed = True
                print(f"{name}: {e}", file=sys.stderr)
        store.rebuild_topics()
        return 1 if failed else 0

    from .server import make_server
    port = getattr(args, "port", 8765)
    try:
        server = make_server(store, port)
    except OSError as e:
        print(f"Could not use port {port} ({e}). Is Throughline already open? Otherwise try: serve --port 8766", file=sys.stderr)
        return 1
    url = f"http://localhost:{port}/"
    print(f"Throughline is open at {url}\nYour record is in {store.folder}\nPress Ctrl+C to stop.")
    if not getattr(args, "no_browser", False):
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
