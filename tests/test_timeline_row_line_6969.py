"""L-ui-modernisation-6969: a document titled by its own first line is not "empty", and a plain board is not a map."""
import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

#: The real `timelineRowDetail`, over elements that only keep their words.
HARNESS = r"""
const vm = require("node:vm");
const said = [];
const node = () => ({ set textContent(v) { said.push(v); }, appendChild() {}, append() {} });
const ctx = { window: {}, document: { createElement: node }, smallButton: (label, title) => { said.push(label, title); return node(); }, mapChip: node };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(require("node:fs").readFileSync(process.argv[1], "utf8"), ctx);
ctx.timelineRowDetail(node(), JSON.parse(process.argv[2])).then(() => console.log(JSON.stringify(said)));
"""


def _said(row: dict) -> list[str]:
    if shutil.which("node") is None:
        pytest.skip("node is not available")
    command = ["node", "-e", HARNESS, str(JS_DIR / "timeline-detail.js"), json.dumps(row)]
    return json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)


def _row(client, title: str, content: str) -> dict:
    made = client.post("/documents", json={"title": title, "content": content})
    assert made.status_code in (200, 201), made.text
    return next(row for row in client.get("/timeline").json()["rows"] if row.get("title") == title)


@pytest.mark.parametrize(
    "content, preview",
    [
        ("# Sourdough method\n\nFeed the starter.", "Feed the starter."),
        ("**Sourdough method**\nFeed the starter.", "Feed the starter."),
        ("Flour first.\nSourdough method", "Flour first."),
        ("# Sourdough method\n", ""),
        # L-timeline-6600: a property block is not the preview, nor is a rule.
        ("---\ntype: recipe\ntags: [bread]\n---\n# Sourdough method\nFeed the starter.", "Feed the starter."),
        ("---\ntype: recipe\n---\n", ""),
        ("***\n\n---\nFeed the starter.", "Feed the starter."),
    ],
)
def test_the_preview_is_the_first_line_after_the_title(client, content, preview):
    assert _row(client, "Sourdough method", content)["preview"] == preview


def test_a_private_documents_preview_says_no_more_than_before(client, session):
    from tessellate.core.database import Document

    made = client.post("/documents", json={"title": "Plan", "content": "# Plan\nthe secret"}).json()
    session.get(Document, made["id"]).is_private = True
    session.commit()
    rows = client.get("/timeline").json()["rows"]
    assert [row["preview"] for row in rows] == ["Plan"]


@pytest.mark.parametrize("words, empty", [(0, True), (2, False)])
def test_only_a_document_with_no_words_is_called_empty(words, empty):
    said = _said({"kind": "document", "snippet": "", "words": words, "id": 1})
    assert ("This document is empty." in said) is empty


@pytest.mark.parametrize("board_type, word", [("board", "board"), ("map", "map")])
def test_a_board_is_opened_by_what_it_is(board_type, word):
    said = _said({"kind": "board", "board": {"id": 1, "type": board_type}, "id": 1})
    assert f"Open this {word} on the whiteboard" in said
    assert any(label.endswith(f"Open this {word}") for label in said)
