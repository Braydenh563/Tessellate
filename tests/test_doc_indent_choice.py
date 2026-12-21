"""Source text: docIndent is extracted from its classic script and run in node with stub prefs (no module exports).

L-documents-1103: the code status bar shows the indent in use and a choice
from it holds for that document; Detect drops the choice."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _block(name: str, start: str, end: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    a = text.index(start)
    return text[a : text.index(end, a) + len(end)]


def _run(stored, content, steps):
    script = (
        "const store = { 'doc-indents': %s }; const prefs = { json: (k, d) => store[k] ? JSON.parse(store[k]) : d,"
        " set: (k, v) => { store[k] = v; } }; let currentDoc = { id: 7, content: %s }; let synced = 0;"
        "function docCmSyncCodeTools() { synced += 1; } function $() { return null; }\n%s\n%s\n"
        "const out = []; for (const s of %s) { if (s !== 'read') docIndent.choose(s); out.push(docIndent.unit({ indent: '  ' })); }"
        "console.log(JSON.stringify([out, synced]));"
    ) % (
        json.dumps(json.dumps(stored)) if stored else "undefined",
        json.dumps(content),
        _block("documents-file-kind.js", "  function docDetectIndent(", "\n  }\n"),
        _block("documents-code-indent.js", "const docIndent = {", "\n};\n"),
        json.dumps(steps),
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_the_file_indent_is_read_when_nothing_is_chosen():
    assert _run(None, "def f():\n    return 1\n", ["read"]) == [["    "], 0]


def test_a_choice_wins_and_detect_drops_it():
    units, synced = _run(None, "def f():\n    return 1\n", ["\t", "  ", None])
    assert units == ["\t", "  ", "    "] and synced == 3


def test_a_stored_choice_is_per_document():
    assert _run({"7": "\t", "8": "  "}, "a\n    b\n", ["read"])[0] == ["\t"]
    assert _run({"8": "\t"}, "a\n    b\n", ["read"])[0] == ["    "]


def test_the_editor_takes_its_unit_from_the_choice():
    body = _block("documents-code.js", "function docCodeEditing(CM, type) {", "\n}\n")
    assert "indentUnit.of(docIndent.show(docIndent.unit(type)))" in body
