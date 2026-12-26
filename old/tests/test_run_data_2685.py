"""Source text: what the page does with a pick needs a browser and a sandboxed frame, so its order is read from its source.

Notebook data for a code run (L-documents-2685): picked per run, read-only, and nothing private in it.

The server decides what can be read (no browser needed); the sandbox's side is its own source run in node and Python."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.api import routes_run_data, run_sandbox
from tests.test_private_spaces import _in, _space, signed_in  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/tessellate/api/run_sandbox_assets"
node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _note(client, content, tags, **extra):
    made = client.post("/entries", json={"content": content, "tags": tags}, **extra)
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _csv(client, title, content, **extra):
    made = client.post("/documents", json={"title": title, "content": content, "file_type": "csv"}, **extra)
    assert made.status_code == 201, made.text
    return made.json()["id"]


def test_the_notes_with_a_tag_come_whole_and_oldest_first(client):
    _note(client, "# Kiln\nFire on Friday", ["clay"])
    _note(client, "buy glaze", ["Clay", "shop"])
    _note(client, "elsewhere", ["garden"])
    body = client.get("/documents/run-data/notes", params={"tag": "clay"}).json()
    assert [n["title"] for n in body["notes"]] == ["Kiln", "buy glaze"]
    assert set(body["notes"][0]) == {"title", "text", "tags", "date"} and "Fire on Friday" in body["notes"][0]["text"]
    assert body["left_out"] == 0


def test_a_private_note_is_never_named_counted_or_sent(signed_in):  # noqa: F811
    client = signed_in
    done = client.post("/private-spaces/unlock", json={"secret": "first-pass"})
    assert done.status_code == 200
    vault = _space(client)
    _note(client, "open words", ["clay"])
    hidden = _note(client, "hidden words one", ["clay", "only-private"])
    done = client.post(f"/entries/{hidden}/privacy", json={"private": True})
    assert done.status_code == 200
    _note(client, "hidden words two", ["clay", "only-space"], headers=_in(client, vault))
    for headers in ({}, _in(client, "all"), _in(client, vault)):
        choices = client.get("/documents/run-data/choices", headers=headers).json()
        assert not {t["name"] for t in choices["tags"]} & {"only-private", "only-space"}, headers
        sent = client.get("/documents/run-data/notes", params={"tag": "clay"}, headers=headers).text
        assert "hidden words" not in sent, headers
    choices = client.get("/documents/run-data/choices").json()
    assert choices["tags"] == [{"name": "clay", "notes": 1}]


def test_a_private_or_binned_file_is_neither_listed_nor_read(signed_in):  # noqa: F811
    client = signed_in
    client.post("/private-spaces/unlock", json={"secret": "first-pass"})
    vault = _space(client)
    _csv(client, "open.csv", "a,b\n1,2\n")
    sealed = _csv(client, "sealed.csv", "a,b\n3,4\n", headers=_in(client, vault))
    gone = _csv(client, "gone.csv", "a\n5\n")
    client.delete(f"/documents/{gone}")
    for headers in ({}, _in(client, "all"), _in(client, vault)):
        listed = client.get("/documents/run-data/choices", headers=headers).text
        assert "sealed.csv" not in listed
        for held in (sealed, gone):
            refused = client.get(f"/documents/run-data/csv/{held}", headers=headers)
            assert refused.status_code == 404
    listed = client.get("/documents/run-data/choices").json()["csv"]
    assert [d["title"] for d in listed] == ["open.csv"]


def test_the_choices_stop_at_the_limit(client):
    for name in ("one.csv", "two.csv"):
        _csv(client, name, "a\n1\n")
    _note(client, "a note", ["clay", "kiln"])
    choices = client.get("/documents/run-data/choices", params={"limit": 1}).json()
    assert [len(choices["csv"]), len(choices["tags"])] == [1, 1]


def test_an_archived_note_is_left_out_as_an_archived_file_is(client):
    kept = _note(client, "still here", ["clay"])
    away = _note(client, "put away", ["clay"])
    done = client.post(f"/entries/{away}/archive")
    assert done.status_code == 200
    notes = client.get("/documents/run-data/notes", params={"tag": "clay"}).json()["notes"]
    assert kept and [n["title"] for n in notes] == ["still here"]


def test_a_text_document_is_not_a_file_to_read_here(client):
    prose = client.post("/documents", json={"title": "Plan", "content": "words"}).json()["id"]
    refused = client.get(f"/documents/run-data/csv/{prose}")
    assert refused.status_code == 404


def test_both_kinds_stop_at_the_size_limit(client, monkeypatch):
    monkeypatch.setattr(routes_run_data, "MAX_CHARS", 130)
    big = _csv(client, "big.csv", "a,b\n" + "1,2\n" * 60)
    refused = client.get(f"/documents/run-data/csv/{big}")
    assert refused.status_code == 413
    for n in range(3):
        _note(client, f"note {n} with some words", ["clay"])
    body = client.get("/documents/run-data/notes", params={"tag": "clay"}).json()
    assert len(body["notes"]) == 1 and body["left_out"] == 2


def _runner() -> dict:
    space: dict = {}
    exec(compile(run_sandbox.PY_RUNNER, "<runner>", "exec"), space)  # noqa: S102
    return space


DATA = {"csv": [["name", "n"], ["a", 2]], "notes": [{"title": "T", "text": "body", "tags": ["x"], "date": "2026-12-22"}]}


def _said(space, code):
    said: list[str] = []
    space["_mm_run"](code, lambda level, text, line, uncaught: said.append(f"{level}:{text}"))
    return said


def test_python_reads_it_and_cannot_change_it():
    space = _runner()
    space["_mm_data"](json.dumps(DATA))
    assert _said(space, "print(notebook.csv[1][1] + 1, notebook.notes[0].title)") == ["log:3 T"]
    for write in ("notebook = 1", "del notebook", "notebook.csv = 1", "notebook.csv[0][0] = 1", "notebook.notes[0].title = 'x'"):
        assert any(row.startswith("error:") for row in _said(space, write)), write


def test_python_has_no_notebook_without_a_pick_even_after_one():
    space = _runner()
    space["_mm_data"](json.dumps(DATA))
    space["_mm_data"]("")
    assert "is not defined" in " ".join(_said(space, "print(notebook)"))
    assert "_MM_NS.clear(); _MM_DATA.clear()" in (ASSETS / "py_worker.js").read_text(encoding="utf-8"), "another document's console"


@node
def test_javascript_reads_it_and_cannot_change_it():
    page = (ASSETS / "sandbox_page.html").read_text(encoding="utf-8")
    source = page[page.index("  function notebookLine(") : page.index("  function runJs(")]
    data = {**DATA, "notes": [{**DATA["notes"][0], "text": "</script> \u2028 `${1}`", "__proto__x": 1}]}
    script = source + (
        "\nconst line = notebookLine({ data: JSON.parse(process.argv[1]) }); global.self = global; global.out = [];"
        "(0, eval)(line + `out.push(notebook.csv[1][1], notebook.notes[0].text);"
        " try { (function () { 'use strict'; notebook.csv[1][1] = 9; })(); } catch (e) { out.push(e.name); }"
        " try { (function () { 'use strict'; delete self.notebook; })(); } catch (e) { out.push(e.name); }"
        " try { Object.defineProperty(self, 'notebook', { value: 1 }); } catch (e) { out.push(e.name); }"
        " try { (function () { 'use strict'; notebook = 1; })(); } catch (e) { out.push(e.name); } out.push(Object.isFrozen(notebook.notes[0].tags))`);"
        "console.log(JSON.stringify({ out: global.out, one: !/[\\n\\u2028\\u2029]/.test(line), tag: line.includes('</'), none: notebookLine({}) }));"
    )
    done = subprocess.run(["node", "-e", script, json.dumps(data)], capture_output=True, text=True, check=True, timeout=30)
    got = json.loads(done.stdout)
    assert got["out"] == [2, "</script> \u2028 `${1}`", "TypeError", "TypeError", "TypeError", "TypeError", True]
    assert got["one"] and not got["tag"], "one line, so a run's line numbers stay the document's"
    assert got["none"] == ""


def test_a_run_sends_nothing_unless_something_was_picked_and_lets_the_pick_go():
    data = (ROOT / "frontend/js/documents-code-data.js").read_text(encoding="utf-8")
    take = data[data.index("async function take(") : data.index("const missing")]
    assert "if (given) message.data = given.data;" in take
    assert "if (!chosen) return null;" in take and "pick = null" in take
    assert not re.search(r"localStorage|sessionStorage|savePref", data), "a pick is never kept"


def test_the_pick_is_kept_until_nothing_else_can_stop_the_run_and_a_sketch_is_given_none():
    code = (ROOT / "frontend/js/documents-code.js").read_text(encoding="utf-8")
    assert code.index("docRunPythonMissing();") < code.index("docDebugBreaks.before(")
    data = (ROOT / "frontend/js/documents-code-data.js").read_text(encoding="utf-8")
    assert 'if (kind === "p5")' in data
    page = (ASSETS / "sandbox_page.html").read_text(encoding="utf-8")
    assert "notebookLine" not in page[page.index("function runP5(") : page.index("function runJsDebug(")]


@node
def test_a_wide_file_stops_at_the_cell_limit():
    run = (ROOT / "frontend/js/documents-code-run.js").read_text(encoding="utf-8")
    part = run[run.index("const DOC_SQL_CSV_ROWS") : run.index("//: The CSV documents the query names")]
    script = part + (
        "\nconst wide = Array.from({ length: 1000 }, (_, i) => 'c' + i).join(',') + '\\n' + 'x\\n'.repeat(5000);"
        "const t = docSqlCsvTable('w', wide); const s = docSqlCsvTable('s', 'a,b\\n1,2');"
        "console.log(JSON.stringify([t.rows.length, t.cut, s.rows, s.cut]));"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert json.loads(done.stdout or "null") == [1000, True, [[1, 2]], False], done.stderr[:400]


@node
def test_debug_freezes_it_too():
    from tests.test_run_debug_js import _node

    #: The interpreter ignores a write to a read-only value where a strict worker raises: the value is what is asserted.
    program = """function quietly(f) { try { f(); } catch (e) { return e.name; } }
quietly(() => { notebook.csv[1][1] = 9; }); quietly(() => { notebook.notes[0].title = "x"; }); quietly(() => { notebook.extra = 1; });
quietly(() => { delete notebook.csv; }); quietly(() => { notebook.notes.push(1); }); quietly(() => { notebook = 5; }); quietly(() => { notebook.csv.length = 0; });
console.log(notebook.csv[1][1], notebook.csv.length, notebook.notes.length, notebook.notes[0].title, notebook.extra);
"""
    got = _node({"one": ["session", program, [], [], [], False, DATA]})["one"]
    assert [m["text"] for m in got if m["t"] == "log"] == ["2 2 1 T undefined"], got


def test_the_sandbox_still_has_no_way_out():
    assert "connect-src 'none'" in run_sandbox.__doc__
    page = (ASSETS / "sandbox_page.html").read_text(encoding="utf-8")
    assert "fetch(" not in page and "XMLHttpRequest" not in page
