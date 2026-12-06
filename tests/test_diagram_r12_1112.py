"""Source text: the behaviour is CSS and front-end script that only a browser renders, and pytest has none, so these pin the rules' text.

R11/R12 leftovers (owner 2026-11-12): the sheet of existing diagrams, the Embed row's picker, the first branch off a decision,
key hints on touch, and a diagram's list and chat words. Source reads; the numbers are in the Playwright sweep named in HISTORY."""

from __future__ import annotations

from pathlib import Path
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_sheet_lists_diagrams_and_new_in_the_dialog_of_choices():
    suggest = _js("diagram-suggest.js")
    body = suggest[suggest.index("async function choose(") : suggest.index("diagramModel.suggest = {")]
    assert 'file_type === "mmd"' in body and "New diagram" in body
    assert 'setAttribute("role", "radiogroup")' in body and "doc-template-choice" in body
    assert "items, choose }" in suggest and "diagramModel.suggest.choose(options)" in _js("documents-mermaid.js")


def test_a_text_box_and_a_board_ask_before_the_builder_and_new_is_empty():
    mermaid = _js("documents-mermaid.js")
    assert "pickExistingDiagram" not in mermaid
    door = mermaid[mermaid.index("async function diagramDoor") :]
    assert 'chooseDiagram({ verb: "Embed" })' in door and 'source: "",' in door
    assert "Add a block first, or Cancel." in door
    board = _js("whiteboard-interchange.js")
    edit = board[board.index("async function wbEditDiagram") :]
    assert 'chooseDiagram({ verb: "Insert" })' in edit and 'source: d?.data?.mermaid || ""' in edit
    assert "diagram_id" in board[board.index("async function wbInsertDiagram") : board.index("async function wbEditDiagram")]


def test_the_embed_row_reopens_the_picker_when_the_lists_arrive_late():
    editor = frontend_text("editor.js")
    start = editor.index("function editorOpenMenu(")
    warm = editor[editor.index('if (trigger === "[[") {', start) : editor.index("\n}\n", start)]
    assert 'editorOpenMenu(editorMenuState.textarea, "[[")' in warm


def test_the_first_branch_off_a_decision_asks_for_its_words():
    builder = _js("diagram-builder.js")
    add = builder[builder.index("function addBlock(") : builder.index("function nameOnPicture")]
    assert 'joins(S, "ask", edge).then(name)' in add


def test_key_hints_are_not_shown_on_touch():
    assert "(pointer: coarse)" in _js("diagram-steps.js")[:3000]
    css = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text(encoding="utf-8")
    assert "  .dgm-keychip {\n    display: none;\n  }\n}" in css[css.index("(pointer: coarse)", css.index("@container (max-width: 599.98px)")) :]


def test_a_diagram_row_says_diagram_not_a_word_count():
    assert 'doc.file_type === "mmd") return "Diagram"' in frontend_text("library.js")
    assert 'row.file_type === "mmd" ? "diagram"' in _js("chat-attach.js")


def test_the_builders_open_list_includes_diagrams_embedded_in_documents():
    """L-documents-122: the picker listed only .mmd documents, so a diagram written as a mermaid block
    inside a document never showed in "Open an existing diagram"."""
    import json
    import shutil
    import subprocess

    import pytest

    suggest = _js("diagram-suggest.js")
    start = suggest.index("function embeddedDiagrams(")
    fn = suggest[start : suggest.index("\n  }\n", start) + 5]
    if shutil.which("node") is None:
        pytest.skip("needs node")
    docs = [
        {"id": 1, "title": "Plan", "file_type": "md", "content": "# Plan\n\n```mermaid\nflowchart TD\n A-->B\n```\n\ntext\n~~~mermaid\ngraph LR\n C-->D\n~~~\n"},
        {"id": 2, "title": "Notes", "file_type": "md", "content": "```js\nmermaid\n```\nno diagram here"},
        {"id": 3, "title": "Already a diagram", "file_type": "mmd", "content": "```mermaid\nflowchart TD\n```"},
        {"id": 4, "title": "One", "file_type": "md", "content": "```mermaid\nsequenceDiagram\n```"},
    ]
    script = fn + f"\nconsole.log(JSON.stringify(embeddedDiagrams({json.dumps(docs)})));"
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert [(d["id"], d["count"]) for d in out] == [(1, 2), (4, 1)]
    body = suggest[suggest.index("async function choose(") : suggest.index("diagramModel.suggest = {")]
    assert "embedded = false" in body and "/documents/contents" in body and "embeddedDiagrams(" in body
    #: Only the builder's own Open asks for them: Embed and Insert need a .mmd document's source.
    assert "chooseDiagram({ fresh: false, embedded: true })" in _js("documents-mermaid.js")
