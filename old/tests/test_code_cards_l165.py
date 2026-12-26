"""Source text: the card is drawn in a browser the suite has not got; the sweep measures it.

L-documents-165: a code file's Library card says lines and type, draws the
type's glyph and shows its first lines as written, in monospace."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]

SOURCE = "# from tab two\ndef greet(name):\n    return name\n"


def test_the_list_row_keeps_the_file_as_written(client):
    made = client.post("/documents", json={"title": "greet.py", "file_type": "py", "content": SOURCE}).json()
    row = next(r for r in client.get("/documents").json() if r["id"] == made["id"])
    assert row["preview"] == "# from tab two\ndef greet(name):\n    return name"
    assert row["lines"] == 3


def test_prose_keeps_its_flattened_preview(client):
    made = client.post("/documents", json={"title": "n", "file_type": "md", "content": "# Head\n\nSome words here\n"}).json()
    row = next(r for r in client.get("/documents").json() if r["id"] == made["id"])
    assert "\n" not in row["preview"]


def test_the_all_view_card_says_lines_and_type(client):
    made = client.post("/documents", json={"title": "greet.py", "file_type": "py", "content": SOURCE}).json()
    items = client.get("/library").json()["items"]
    item = next(i for i in items if i["kind"] == "document" and i["id"] == made["id"])
    assert item["detail"] == "3 lines · Python"
    assert item["file_type"] == "py"
    assert item["preview"].startswith("# from tab two\n")


def test_the_cards_draw_the_code_glyph_and_monospace():
    """The cards draw the code glyph and monospace: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    cards = frontend_text("library-cards.js")
    assert "loadDocTypeTable.codeKind(item)" in cards and "library-card-preview-code" in cards
    rows = frontend_text("library-docs-images.js")
    assert "loadDocTypeTable.codeKind(doc)" in rows and "doc-list-preview-code" in rows
    assert "cardOpener(title, openDoc, `" in rows
    assert "loadDocTypeTable.codeKind = function (" in frontend_text("library-doc-types.js")
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".doc-list-preview-code" in css and "white-space: pre" in css
