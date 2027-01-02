# Throughline

A private, searchable memory of your AI chats and notes, kept on your own computer.

- **Bring in** ChatGPT and Claude exports (the `.zip` as it arrives), Markdown or text notes, or a folder of them.
- **Search** in plain words, with "quoted phrases" and an "only my words" filter.
- **See topics** and related entries, found from word statistics. No AI model or key is needed.
- **Connect Claude**, or any assistant that supports MCP, so it can search your record. Off until you turn it on, and read-only.
- **Leave** whenever you like: download everything as Markdown.

## Run it

You need Python 3.10 or newer and nothing else. From this folder's parent:

```bash
python throughline                 # opens http://localhost:8765
python throughline import chats.zip notes.md
```

`python build.py` makes `dist/throughline.pyz`, a single file to put on another computer and
start with `python throughline.pyz`.

The record is one SQLite file in `.throughline` in your home folder. Set `THROUGHLINE_HOME` to keep it elsewhere.
To back it up, close the app and copy that folder.

## Privacy, exactly

- The app listens on this computer only and makes no outside connections.
- Other websites in your browser are refused (`_check_caller` in `server.py`).
- The record is **not encrypted**. Anyone who can sign in as you can read it.
- A connected assistant sends the passages it reads to the company that runs it.

## Limits

- Search matches words and word forms, not meanings: "car" does not find "automobile".
- Chats arrive when you import an export. They are not recorded live.
- Images, PDFs and voice memos are not read.
- Two loose files with the same name count as one note, and the later one replaces the earlier. Choose their folder instead.

## Test

```bash
python -m pytest tests
node tests/e2e.cjs screenshots     # needs Playwright
```

| File | Does |
|---|---|
| `throughline/importers.py` | Reads exports and notes |
| `throughline/store.py` | The database, search, related entries, topic map |
| `throughline/topics.py` | Picks out topics |
| `throughline/server.py`, `static/` | The local web app |
| `throughline/mcp.py` | What a connected assistant can do |

Next: search by meaning, more chat services, recording chats as they happen, sync between computers.
