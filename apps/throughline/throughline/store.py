"""The record: one SQLite file in a folder only this account can read."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from . import topics

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL,
  external_id TEXT NOT NULL,
  title TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  fingerprint TEXT NOT NULL,
  UNIQUE (source, external_id)
);
CREATE INDEX IF NOT EXISTS entries_by_date ON entries (created_at);
CREATE TABLE IF NOT EXISTS passages (
  id INTEGER PRIMARY KEY,
  entry_id INTEGER NOT NULL REFERENCES entries (id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  author TEXT NOT NULL CHECK (author IN ('me', 'ai')),
  at INTEGER NOT NULL,
  text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS passages_by_entry ON passages (entry_id, seq);
CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5 (
  text, content='passages', content_rowid='id', tokenize='porter unicode61'
);
CREATE TRIGGER IF NOT EXISTS passages_added AFTER INSERT ON passages BEGIN
  INSERT INTO passages_fts (rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS passages_removed AFTER DELETE ON passages BEGIN
  INSERT INTO passages_fts (passages_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TABLE IF NOT EXISTS entry_topics (
  entry_id INTEGER NOT NULL REFERENCES entries (id) ON DELETE CASCADE,
  topic TEXT NOT NULL,
  weight REAL NOT NULL,
  PRIMARY KEY (entry_id, topic)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS topics_by_name ON entry_topics (topic);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

SOURCES = ("chatgpt", "claude", "file", "note")
MARK_OPEN, MARK_CLOSE = "\x02", "\x03"
SHOWN_TOPICS = 6


@dataclass
class Passage:
    author: str  # "me" or "ai"
    text: str
    at: int


@dataclass
class Entry:
    source: str
    external_id: str
    title: str
    created_at: int
    passages: list[Passage] = field(default_factory=list)

    def fingerprint(self) -> str:
        body = [self.title, self.created_at, [[p.author, p.text, p.at] for p in self.passages]]
        return hashlib.sha256(json.dumps(body).encode()).hexdigest()


def fts_query(text: str) -> str:
    """Turn what a person typed into an FTS query: any word may match, "quoted phrases" stay whole."""
    parts = []
    for phrase, word in re.findall(r'"([^"]+)"|(\w+)', text):
        if phrase:
            found = re.findall(r"\w+", phrase)
            if found:
                parts.append('"' + " ".join(found) + '"')
        else:
            parts.append(word)
    telling = [p for p in parts if p.startswith('"') or (p.lower() not in topics.STOPWORDS and len(p) > 1)]
    return " OR ".join(p if p.startswith('"') else f'"{p}"' for p in (telling or parts))


class Store:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            os.chmod(self.folder, 0o700)
        self.path = self.folder / "throughline.db"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    # ---- writing ---------------------------------------------------------

    def save(self, db: sqlite3.Connection, entry: Entry) -> str:
        """Add or refresh an entry. Returns "added", "updated" or "unchanged"."""
        print_ = entry.fingerprint()
        old = db.execute("SELECT id, fingerprint FROM entries WHERE source = ? AND external_id = ?",
                         (entry.source, entry.external_id)).fetchone()
        if old and old["fingerprint"] == print_:
            return "unchanged"
        if old:
            entry_id = old["id"]
            db.execute("DELETE FROM passages WHERE entry_id = ?", (entry_id,))
            db.execute("UPDATE entries SET title = ?, created_at = ?, fingerprint = ? WHERE id = ?",
                       (entry.title, entry.created_at, print_, entry_id))
        else:
            entry_id = db.execute(
                "INSERT INTO entries (source, external_id, title, created_at, fingerprint) VALUES (?, ?, ?, ?, ?)",
                (entry.source, entry.external_id, entry.title, entry.created_at, print_)).lastrowid
        db.executemany("INSERT INTO passages (entry_id, seq, author, at, text) VALUES (?, ?, ?, ?, ?)",
                       [(entry_id, i, p.author, p.at, p.text) for i, p in enumerate(entry.passages)])
        return "updated" if old else "added"

    def add_note(self, text: str, title: str = "") -> int:
        now = int(time.time())
        title = title.strip() or text.strip().splitlines()[0].lstrip("# ")[:80]
        entry = Entry("note", str(uuid.uuid4()), title, now, [Passage("me", text.strip(), now)])
        with self.connect() as db:
            self.save(db, entry)
            new = db.execute("SELECT id FROM entries WHERE external_id = ?", (entry.external_id,)).fetchone()["id"]
        self.rebuild_topics()
        return new

    def delete_entry(self, entry_id: int) -> bool:
        with self.connect() as db:
            gone = db.execute("DELETE FROM entries WHERE id = ?", (entry_id,)).rowcount > 0
        if gone:
            self.rebuild_topics()
        return gone

    def delete_source(self, source: str) -> int:
        with self.connect() as db:
            count = db.execute("DELETE FROM entries WHERE source = ?", (source,)).rowcount
        self.rebuild_topics()
        return count

    def rebuild_topics(self) -> None:
        with self.connect() as db:
            # Take the write lock first, so that two rebuilds cannot interleave.
            db.execute("DELETE FROM entry_topics")
            counts = {r["id"]: topics.terms(r["title"]) for r in db.execute("SELECT id, title FROM entries")}
            for r in db.execute("SELECT entry_id, text FROM passages"):
                counts[r["entry_id"]].update(topics.terms(r["text"]))
            db.executemany("INSERT INTO entry_topics (entry_id, topic, weight) VALUES (?, ?, ?)",
                           ((e, t, w) for e, ts in topics.rank(counts).items() for t, w in ts))

    # ---- settings --------------------------------------------------------

    def assistants_allowed(self) -> bool:
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key = 'assistants'").fetchone()
        return bool(row and row["value"] == "on")

    def allow_assistants(self, allowed: bool) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO settings VALUES ('assistants', ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                       ("on" if allowed else "off",))

    # ---- reading ---------------------------------------------------------

    def stats(self) -> dict:
        with self.connect() as db:
            rows = db.execute("SELECT source, COUNT(*) AS n, MIN(created_at) AS first, MAX(created_at) AS last "
                              "FROM entries GROUP BY source ORDER BY source").fetchall()
        return {"total": sum(r["n"] for r in rows), "sources": [dict(r) for r in rows]}

    @staticmethod
    def _filters(source, author, after, before) -> tuple[str, list]:
        sql, args = "", []
        for clause, value in (("e.source = ?", source), ("p.author = ?", author),
                              ("p.at >= ?", after), ("p.at < ?", before)):
            if value:
                sql += f" AND {clause}"
                args.append(value)
        return sql, args

    def search(self, text: str, *, source=None, author=None, after=None, before=None, limit: int = 30) -> list[dict]:
        """Best entries first, each with its best-matching passage."""
        query = fts_query(text)
        if not query:
            return []
        where, args = self._filters(source, author, after, before)
        with self.connect() as db:
            hits = db.execute(
                "SELECT p.entry_id, p.id AS passage_id, p.author, p.at, bm25(passages_fts) AS score "
                "FROM passages_fts JOIN passages p ON p.id = passages_fts.rowid JOIN entries e ON e.id = p.entry_id "
                f"WHERE passages_fts MATCH ?{where} ORDER BY score LIMIT 1000", [query, *args]).fetchall()
            found: dict[int, dict] = {}
            for h in hits:
                if h["entry_id"] in found:
                    found[h["entry_id"]]["matches"] += 1
                elif len(found) < limit:
                    found[h["entry_id"]] = {"passage_id": h["passage_id"], "author": h["author"], "at": h["at"], "matches": 1}
            for entry_id, hit in found.items():
                hit["snippet"] = db.execute(
                    "SELECT snippet(passages_fts, 0, ?, ?, '…', 40) AS s FROM passages_fts WHERE passages_fts MATCH ? AND rowid = ?",
                    (MARK_OPEN, MARK_CLOSE, query, hit["passage_id"])).fetchone()["s"]
                hit.update(self._card(db, entry_id))
        return list(found.values())

    @staticmethod
    def _card(db, entry_id: int) -> dict:
        card = dict(db.execute("SELECT id, source, title, created_at FROM entries WHERE id = ?", (entry_id,)).fetchone())
        card["topics"] = [r["topic"] for r in db.execute(
            "SELECT topic FROM entry_topics WHERE entry_id = ? ORDER BY weight DESC, topic LIMIT ?", (entry_id, SHOWN_TOPICS))]
        return card

    def recent(self, *, source=None, topic=None, limit: int = 30, offset: int = 0) -> list[dict]:
        where, args = "1", []
        if source:
            where += " AND source = ?"
            args.append(source)
        if topic:
            where += " AND id IN (SELECT entry_id FROM entry_topics WHERE topic = ?)"
            args.append(topic)
        with self.connect() as db:
            rows = db.execute(f"SELECT id FROM entries WHERE {where} ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                              [*args, limit, offset]).fetchall()
            cards = []
            for r in rows:
                card = self._card(db, r["id"])
                first = db.execute("SELECT substr(text, 1, 240) AS s, author FROM passages WHERE entry_id = ? ORDER BY seq LIMIT 1",
                                   (r["id"],)).fetchone()
                card.update(snippet=first["s"] if first else "", author=first["author"] if first else "me", at=card["created_at"])
                cards.append(card)
        return cards

    def entry(self, entry_id: int) -> dict | None:
        with self.connect() as db:
            if not db.execute("SELECT 1 FROM entries WHERE id = ?", (entry_id,)).fetchone():
                return None
            found = self._card(db, entry_id)
            found["passages"] = [dict(r) for r in db.execute(
                "SELECT id, author, at, text FROM passages WHERE entry_id = ? ORDER BY seq", (entry_id,))]
            # Weights are unit length, so this sum is the cosine similarity of the two entries.
            related = db.execute(
                "SELECT b.entry_id AS id, SUM(a.weight * b.weight) AS likeness, GROUP_CONCAT(b.topic, '|') AS shared "
                "FROM entry_topics a JOIN entry_topics b ON b.topic = a.topic AND b.entry_id <> a.entry_id "
                "WHERE a.entry_id = ? GROUP BY b.entry_id HAVING likeness > 0.08 ORDER BY likeness DESC, b.entry_id LIMIT 6",
                (entry_id,)).fetchall()
            found["related"] = [{**self._card(db, r["id"]), "shared": r["shared"].split("|")[:3]} for r in related]
        return found

    def topic_map(self, limit: int = 40) -> dict:
        with self.connect() as db:
            nodes = [dict(r) for r in db.execute(
                "SELECT topic, COUNT(*) AS entries FROM entry_topics GROUP BY topic HAVING entries > 1 "
                "ORDER BY entries DESC, SUM(weight) DESC, topic LIMIT ?", (limit,))]
            names = [n["topic"] for n in nodes]
            marks = ",".join("?" * len(names))
            links = [dict(r) for r in db.execute(
                "SELECT a.topic AS a, b.topic AS b, COUNT(*) AS entries FROM entry_topics a "
                "JOIN entry_topics b ON a.entry_id = b.entry_id AND a.topic < b.topic "
                f"WHERE a.topic IN ({marks}) AND b.topic IN ({marks}) GROUP BY a.topic, b.topic ORDER BY entries DESC LIMIT 120",
                names + names)] if names else []
        return {"topics": nodes, "links": links}

    def all_ids(self) -> list[int]:
        with self.connect() as db:
            return [r["id"] for r in db.execute("SELECT id FROM entries ORDER BY created_at, id")]
