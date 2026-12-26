"""Source text: the browser offers the document; here the pieces the server must give it are asked for (L-general-8620)."""

from __future__ import annotations

from tessellate.core import filetypes
from tests._app_js import JS_DIR


def test_the_server_says_how_long_a_text_document_may_be(client):
    said = client.get("/documents/file-types").json()
    assert said["code_max_chars"] == filetypes.max_chars("txt")


def test_a_paste_too_long_for_a_note_can_be_kept_as_a_text_document(client):
    text = "word " * 200_000
    refused = client.post("/entries", json={"content": text})
    assert refused.status_code == 422
    made = client.post("/documents", json={"title": "Paste", "content": text, "file_type": "txt"})
    assert made.status_code == 201


def test_both_capture_surfaces_offer_it():
    """Source text: two capture surfaces must call one offer; no request shows it."""
    for name in ("capture-save.js", "capture-card.js"):
        text = (JS_DIR / name).read_text(encoding="utf-8")
        assert "note-over-limit.js" in text and "offerDocument" in text, name
    script = (JS_DIR / "note-over-limit.js").read_text(encoding="utf-8")
    assert "code_max_chars" in script and "pushUndo(" in script
