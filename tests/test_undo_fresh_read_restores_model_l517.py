"""L517: Undo of a fresh read puts back the reading and who read it. A typed
vision reading may carry `model`; without it the stored name is left alone."""

from __future__ import annotations


import pytest
from tests._app_js import frontend_text

pytestmark = pytest.mark.usefixtures("app_state")



def _media(client) -> int:
    files = {"file": ("shot.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")}
    return client.post("/media/upload", files=files, data={"direct": "true"}).json()["id"]


def test_a_media_reading_written_with_a_model_names_that_model(client):
    mid = _media(client)
    client.post(f"/media/{mid}/vision-ocr", json={"text": "New read", "model": "big-vision:7b"})
    client.post(f"/media/{mid}/vision-ocr", json={"text": "Old read", "model": "small-vision:2b"})
    got = client.post(f"/media/{mid}/vision-ocr", json={"text": "Old read"}).json()
    assert got["vision_ocr_model"] == "small-vision:2b"


def test_an_attachment_reading_written_with_a_model_names_that_model(client):
    created = client.post("/entries", json={"content": "host note"}).json()
    files = {"file": ("scan.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")}
    aid = client.post(f"/entries/{created['id']}/files", files=files).json()["attachments"][-1]["id"]
    got = client.post(f"/files/{aid}/analyse", json={"kind": "vision", "text": "Old read", "model": "small-vision:2b"}).json()
    assert got["vision_ocr_model"] == "small-vision:2b"
    got = client.post(f"/files/{aid}/analyse", json={"kind": "vision", "text": "Edited"}).json()
    assert got["vision_ocr_model"] == "small-vision:2b"


def test_the_fresh_read_undo_carries_the_model_before_and_after():
    js = frontend_text("library.js")
    assert 'const beforeModel = image.vision_ocr_model || "";' in js
    # `before` holds both kinds since a page's read is one undo (2026-12-22).
    assert "ocrTextWriter(image, kind, before[kind], false, beforeModel)" in js
    assert 'if (kind === "vision-ocr" && model !== undefined) payload.model = model;' in js
