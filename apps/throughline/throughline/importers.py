"""Read ChatGPT exports, Claude exports, and note files.

An export may arrive as the .zip the service emails you or as the .json inside it.
"""
from __future__ import annotations

import json
import re
import time
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from .store import Entry, Passage, Store

NOTE_TYPES = {".md", ".markdown", ".txt"}
MAX_NOTE = 20 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024 * 1024


class ImportProblem(Exception):
    """Something the user can act on."""


@dataclass
class Result:
    counts: Counter = field(default_factory=Counter)
    skipped: int = 0

    def summary(self) -> str:
        text = f"{self.counts['added']} added, {self.counts['updated']} updated, {self.counts['unchanged']} already here"
        return text + (f", {self.skipped} skipped (empty or unreadable)" if self.skipped else "")


def _when(value, fallback: int) -> int:
    """ChatGPT uses seconds since 1970, Claude uses ISO dates."""
    try:
        if isinstance(value, str):
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return int(moment.timestamp())
        if isinstance(value, (int, float)) and value > 0:
            return int(value)
    except (ValueError, OverflowError, OSError):
        pass
    return fallback


def _chatgpt(chat: dict) -> Entry:
    created = _when(chat.get("create_time"), int(time.time()))
    nodes = chat["mapping"]
    # Edited prompts leave abandoned branches, so walk back from the last message the user saw.
    node_id, path = chat.get("current_node"), []
    if node_id not in nodes:
        node_id = next((i for i in reversed(list(nodes)) if not nodes[i].get("children")), None)
    seen = set()
    while node_id in nodes and node_id not in seen:
        seen.add(node_id)
        path.append(nodes[node_id])
        node_id = nodes[node_id].get("parent")
    passages = []
    for node in reversed(path):
        message = node.get("message") or {}
        role = (message.get("author") or {}).get("role")
        content = message.get("content") or {}
        if role not in ("user", "assistant") or content.get("content_type") not in ("text", "multimodal_text"):
            continue
        if (message.get("metadata") or {}).get("is_visually_hidden_from_conversation"):
            continue
        parts = [p if isinstance(p, str) else p.get("text") for p in content.get("parts") or [] if isinstance(p, (str, dict))]
        text = "\n\n".join(p for p in parts if isinstance(p, str) and p.strip()).strip()
        if text:
            passages.append(Passage("me" if role == "user" else "ai", text, _when(message.get("create_time"), created)))
    key = chat.get("conversation_id") or chat.get("id") or f"{created}:{chat.get('title')}"
    return Entry("chatgpt", str(key), (chat.get("title") or "").strip() or "Untitled chat", created, passages)


def _claude(chat: dict) -> Entry:
    created = _when(chat.get("created_at"), int(time.time()))
    passages = []
    for message in chat["chat_messages"]:
        blocks = [b.get("text") for b in message.get("content") or [] if isinstance(b, dict) and b.get("type") == "text"]
        text = "\n\n".join(b for b in blocks if isinstance(b, str) and b.strip()) or message.get("text") or ""
        files = [a.get("extracted_content") for a in message.get("attachments") or [] if isinstance(a, dict)]
        text = "\n\n".join([text.strip(), *(f.strip() for f in files if isinstance(f, str))]).strip()
        if text:
            passages.append(Passage("me" if message.get("sender") == "human" else "ai", text,
                                    _when(message.get("created_at"), created)))
    return Entry("claude", str(chat.get("uuid") or f"{created}:{chat.get('name')}"),
                 (chat.get("name") or "").strip() or "Untitled chat", created, passages)


def _note(name: str, raw: bytes, modified: int) -> Entry:
    text = raw.decode("utf-8-sig", errors="replace").strip()
    body = re.sub(r"\A---\s*\n.*?\n---\s*(?:\n|\Z)", "", text, flags=re.DOTALL).strip()
    heading = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
    title = heading.group(1).strip() if heading else PurePosixPath(name).stem
    return Entry("file", name, title[:200], modified, [Passage("me", body, modified)] if body else [])


def _chats(raw: bytes, name: str) -> list[dict] | None:
    """The conversations in a JSON file, or None if it is not a chat export."""
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError, RecursionError) as e:
        raise ImportProblem(f"{name} is not valid JSON, so it may be cut short. Try downloading the export again.") from e
    if isinstance(data, dict):
        data = data.get("conversations")
    if not isinstance(data, list):
        return None
    chats = [c for c in data if isinstance(c, dict) and ("mapping" in c or "chat_messages" in c)]
    return chats if chats or not data else None


def _save_all(store: Store, entries, result: Result) -> None:
    with store.connect() as db:
        for make in entries:
            try:
                entry = make()
            except (KeyError, TypeError, AttributeError):
                result.skipped += 1  # one odd conversation must not lose the other thousand
                continue
            if entry.passages:
                result.counts[store.save(db, entry)] += 1
            else:
                result.skipped += 1


def _chat_makers(chats: list[dict]):
    return ((lambda c=c: _chatgpt(c) if "mapping" in c else _claude(c)) for c in chats)


def import_file(store: Store, path: Path, name: str, modified: int | None = None) -> Result:
    """Import one file. `name` is what the user calls it. Call store.rebuild_topics() afterwards."""
    name = name.replace("\\", "/").lstrip("/")
    kind = PurePosixPath(name).suffix.lower()
    modified = modified or int(path.stat().st_mtime)
    result = Result()
    if kind in NOTE_TYPES:
        if path.stat().st_size > MAX_NOTE:
            raise ImportProblem("That file is over 20 MB, which is too large for a note.")
        _save_all(store, [lambda: _note(name, path.read_bytes(), modified)], result)
    elif kind == ".json":
        chats = _chats(path.read_bytes(), name)
        if chats is None:
            raise ImportProblem(f"{name} has no ChatGPT or Claude conversations in it. Look for conversations.json in the export.")
        _save_all(store, _chat_makers(chats), result)
    elif kind == ".zip":
        _import_zip(store, path, name, result)
    else:
        raise ImportProblem(f"Cannot read {kind or 'this kind of'} files yet. Use .zip, .json, .md or .txt.")
    return result


def _import_zip(store: Store, path: Path, name: str, result: Result) -> None:
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise ImportProblem(f"{name} is not a readable zip. Try downloading it again.") from e
    with archive:
        members = [m for m in archive.infolist() if not m.is_dir() and not m.filename.startswith("__MACOSX/")]
        exports = [m for m in members if re.fullmatch(r"conversations.*\.json", PurePosixPath(m.filename).name)]
        try:
            if exports:
                for m in exports:
                    if m.file_size > MAX_JSON:
                        raise ImportProblem(f"{m.filename} is over 2 GB, which is too large to import.")
                    _save_all(store, _chat_makers(_chats(archive.read(m), m.filename) or []), result)
                return
            notes = [m for m in members if PurePosixPath(m.filename).suffix.lower() in NOTE_TYPES
                     and not any(part.startswith(".") for part in PurePosixPath(m.filename).parts)]
            if not notes:
                raise ImportProblem(f"{name} has no conversations.json and no .md or .txt notes in it.")
            result.skipped += sum(m.file_size > MAX_NOTE for m in notes)
            _save_all(store, ((lambda m=m: _note(m.filename, archive.read(m), _zip_time(m)))
                              for m in notes if m.file_size <= MAX_NOTE), result)
        except (RuntimeError, zipfile.BadZipFile, NotImplementedError) as e:
            raise ImportProblem(f"{name} could not be unpacked. It may be damaged or password-protected.") from e


def _zip_time(member: zipfile.ZipInfo) -> int:
    try:
        return int(datetime(*member.date_time).timestamp())
    except (ValueError, OverflowError, OSError):
        return int(time.time())
