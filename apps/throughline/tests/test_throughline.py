import http.client
import json
import os
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

import pytest

from throughline import mcp
from throughline.importers import ImportProblem, import_file
from throughline.server import make_server
from throughline.store import fts_query

ROOT = Path(__file__).resolve().parents[1]


def message(role, text, at=1_700_000_000, kind="text", **extra):
    return {"author": {"role": role}, "create_time": at, "content": {"content_type": kind, "parts": [text]}, **extra}


def chatgpt_chat(title="Sourdough", key="c1", answer="Feed the starter twice a day"):
    return {"title": title, "conversation_id": key, "create_time": 1_700_000_000, "current_node": "d", "mapping": {
        "root": {"message": None, "parent": None, "children": ["s"]},
        "s": {"message": message("system", "hidden system words"), "parent": "root", "children": ["a", "b"]},
        "a": {"message": message("user", "abandoned draft question"), "parent": "s", "children": []},
        "b": {"message": message("user", "Why is my sourdough flat?"), "parent": "s", "children": ["c"]},
        "c": {"message": message("assistant", "print('x')", kind="code"), "parent": "b", "children": ["d"]},
        "d": {"message": message("assistant", answer), "parent": "c", "children": []},
    }}


CLAUDE_CHAT = {"uuid": "u1", "name": "Pricing", "created_at": "2026-03-04T10:00:00Z", "chat_messages": [
    {"sender": "human", "created_at": "2026-03-04T10:00:00Z", "text": "", "content": [{"type": "text", "text": "Should we charge 49 dollars monthly?"}]},
    {"sender": "assistant", "created_at": "2026-03-04T10:01:00Z", "text": "Yes, start at 49.", "content": []}]}


def write(path, data):
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_chatgpt_keeps_only_the_branch_and_messages_the_user_saw(store, tmp_path):
    import_file(store, write(tmp_path / "conversations.json", [chatgpt_chat()]), "conversations.json")
    entry = store.entry(store.all_ids()[0])
    assert [(p["author"], p["text"]) for p in entry["passages"]] == [
        ("me", "Why is my sourdough flat?"), ("ai", "Feed the starter twice a day")]


def test_claude_reads_blocks_plain_text_and_dates(store, tmp_path):
    import_file(store, write(tmp_path / "conversations.json", [CLAUDE_CHAT]), "conversations.json")
    entry = store.entry(store.all_ids()[0])
    assert [p["text"] for p in entry["passages"]] == ["Should we charge 49 dollars monthly?", "Yes, start at 49."]
    assert entry["created_at"] == 1772618400


def test_reimport_adds_nothing_and_an_edit_replaces_the_old_words(store, tmp_path):
    f = write(tmp_path / "conversations.json", [chatgpt_chat()])
    assert import_file(store, f, f.name).counts["added"] == 1
    assert import_file(store, f, f.name).counts["unchanged"] == 1
    write(f, [chatgpt_chat(answer="Use warmer water")])
    assert import_file(store, f, f.name).counts["updated"] == 1
    assert store.search("warmer")
    assert not store.search("feed"), "replaced words are still findable"


def test_one_broken_chat_does_not_lose_the_rest(store, tmp_path):
    f = write(tmp_path / "conversations.json", [{"mapping": None}, chatgpt_chat()])
    result = import_file(store, f, f.name)
    assert (result.counts["added"], result.skipped) == (1, 1)


def test_zip_export_and_zip_of_notes(store, tmp_path):
    with zipfile.ZipFile(tmp_path / "export.zip", "w") as z:
        z.writestr("conversations-000.json", json.dumps([chatgpt_chat()]))
        z.writestr("conversations-001.json", json.dumps([chatgpt_chat(key="c2")]))
        z.writestr("readme.txt", "not a note")
    assert import_file(store, tmp_path / "export.zip", "export.zip").counts["added"] == 2
    with zipfile.ZipFile(tmp_path / "vault.zip", "w") as z:
        z.writestr("vault/a.md", "---\ntags: x\n---\n# Garden plan\nPlant tomatoes")
        z.writestr("vault/.trash/b.md", "deleted thing")
    assert import_file(store, tmp_path / "vault.zip", "vault.zip").counts["added"] == 1
    assert store.search("tomatoes")[0]["title"] == "Garden plan"


@pytest.mark.parametrize("name, content", [("a.json", "[{"), ("a.json", '[{"x": 1}]'), ("a.zip", "not a zip"), ("a.pdf", "x")])
def test_unusable_files_say_why(store, tmp_path, name, content):
    with pytest.raises(ImportProblem):
        import_file(store, write(tmp_path / name, content), name)


def test_plain_questions_and_odd_characters_are_safe_to_search(store):
    store.add_note("We decided to launch in Lisbon")
    assert store.search("where did we decide to launch?")[0]["title"] == "We decided to launch in Lisbon"
    assert store.search('"launch in Lisbon"') and not store.search('"Lisbon launch"')
    for odd in ['"', "AND OR NOT", "a* NEAR(", "'; DROP TABLE entries;--", "", "???"]:
        store.search(odd)
    assert fts_query("the and") != "", "a search of only common words should still look"


def test_only_my_words(store, tmp_path):
    import_file(store, write(tmp_path / "conversations.json", [chatgpt_chat()]), "conversations.json")
    assert store.search("starter") and not store.search("starter", author="me")


def test_topics_link_related_entries_and_deletes_leave_no_trace(store):
    a = store.add_note("sourdough starter needs flour", "One")
    b = store.add_note("my sourdough starter died", "Two")
    for i in range(5):
        store.add_note(f"unrelated number{i} about taxes{i}", f"Other{i}")
    assert [r["id"] for r in store.entry(a)["related"]] == [b]
    assert "sourdough starter" in [t["topic"] for t in store.topic_map()["topics"]]
    store.delete_entry(a)
    assert store.entry(a) is None
    assert [h["id"] for h in store.search("sourdough")] == [b]
    assert not [t for t in store.topic_map()["topics"] if "sourdough" in t["topic"]]
    assert store.entry(b)["related"] == []


@pytest.fixture
def ask(store):
    server = make_server(store, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def request(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request(method, path, body, {"X-Throughline": "1", **(headers or {})})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data
    yield request
    server.shutdown()
    server.server_close()


def test_other_websites_cannot_reach_the_record(ask, store):
    assert ask("GET", "/api/status")[0] == 200
    assert ask("GET", "/api/status", headers={"Host": "evil.example"})[0] == 403
    assert ask("POST", "/api/notes", '{"text": "x"}', {"X-Throughline": ""})[0] == 403
    assert ask("DELETE", "/api/sources/note", headers={"X-Throughline": ""})[0] == 403
    assert store.stats()["total"] == 0


def test_web_import_search_export_and_clean_up(ask, store):
    status, data = ask("POST", "/api/import?name=conversations.json", json.dumps([CLAUDE_CHAT]))
    assert status == 200 and json.loads(data)["added"] == 1
    assert json.loads(ask("GET", "/api/search?q=monthly")[1])[0]["title"] == "Pricing"
    status, data = ask("GET", "/api/export")
    store.folder.joinpath("out.zip").write_bytes(data)
    with zipfile.ZipFile(store.folder / "out.zip") as z:
        assert "charge 49 dollars" in z.read(z.namelist()[0]).decode()
    assert ask("POST", "/api/import?name=x.pdf", "x")[0] == 400
    assert not list(store.folder.glob("upload-*")), "a temporary copy was left behind"


def test_bad_requests_are_refused(ask):
    assert ask("GET", "/api/entries/999")[0] == 404
    assert ask("GET", "/../store.py")[0] == 404
    assert ask("POST", "/api/notes", '{"text": "  "}')[0] == 400
    assert ask("POST", "/api/notes", "[1]")[0] == 400
    assert ask("GET", "/api/search?q=a&source=nope")[0] == 400


def test_assistants_read_nothing_until_allowed(store):
    store.add_note("The launch code word is pelican")
    request = {"id": 1, "method": "tools/call", "params": {"name": "search_memory", "arguments": {"query": "pelican"}}}
    refused = mcp.handle(store, request)["result"]
    assert refused["isError"] and "pelican" not in refused["content"][0]["text"]
    store.allow_assistants(True)
    assert "pelican" in mcp.handle(store, request)["result"]["content"][0]["text"]
    store.allow_assistants(False)
    assert mcp.handle(store, request)["result"]["isError"]


def test_long_entries_come_in_parts(store):
    store.allow_assistants(True)
    entry = store.add_note("x" * 50_000 + "THE END")
    first = mcp.call(store, "read_entry", {"id": entry})
    assert "start=40000" in first and "THE END" not in first
    assert "THE END" in mcp.call(store, "read_entry", {"id": entry, "start": 40_000})


def test_mcp_process_speaks_json_lines_in_any_language(store):
    store.allow_assistants(True)
    store.add_note("café Zürich 東京")
    lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "search_memory", "arguments": {"query": "zürich"}}}]
    done = subprocess.run([sys.executable, str(ROOT), "mcp"], input="\n".join(map(json.dumps, lines)) + "\n",
                          capture_output=True, encoding="utf-8", timeout=30, env={**os.environ, "THROUGHLINE_HOME": str(store.folder)})
    replies = [json.loads(line) for line in done.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2], done.stderr
    assert "東京" in replies[1]["result"]["content"][0]["text"]


def test_a_new_record_with_few_entries_still_shows_related(store):
    ids = [store.add_note(f"dental clinics idea {w}", w) for w in ("alpha", "bravo", "carol")]
    assert {r["id"] for r in store.entry(ids[0])["related"]} == set(ids[1:])
