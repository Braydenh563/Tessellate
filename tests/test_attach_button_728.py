"""Source text: L-chat-728, the owner 2026-12-14: "All compatible files" on the quick-note row's attach button.

The bar's button read as pictures only (an image glyph, "Add pictures or files"). It is the paperclip with "Attach files"
now, as the card's, the note editor's and Chat's are, and the note editor's picker takes the one list (`ATTACH_ACCEPT`)
the capture bar and Chat already use. Audio and video stay out of it on purpose: the note attachment route refuses them
(a recording is an object of its own), so a list that offered them would only fail after the pick."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_every_attach_button_is_a_paperclip_that_says_files():
    bar = re.search(r'<button[^>]*id="capture-bar-picture"[^>]*>.*?</button>', INDEX, re.S).group(0)
    editor = re.search(r'<button[^>]*id="entry-attach-file"[^>]*>.*?</button>', INDEX, re.S).group(0)
    for button in (bar, editor):
        assert "ph-paperclip" in button and "ph-image" not in button
        assert 'title="Attach files"' in button
    assert "Attach files</button>" in editor
    stage = frontend_text("capture-stage.js")
    assert 'captureCardButton("ghost small icon-only", "Attach files", "ph-paperclip", "picture")' in stage


def test_the_note_editor_picker_reads_the_one_list():
    # The list file sets the picker itself (it loads at boot from wiring.js), so no boot script carries the line.
    js = frontend_text("attach-accept.js")
    assert 'getElementById("entry-attach-file-input")' in js
    assert "entryPick.accept = ATTACH_ACCEPT" in js


def test_the_one_list_names_no_audio_or_video_the_route_would_refuse(client):
    """Every type the pickers offer is one the upload route takes; audio and video are in neither."""
    listed = run(function("attach-accept.js", "ATTACH_ACCEPT"), "", "return ATTACH_ACCEPT;").split(",")
    media = (".mp3", ".wav", ".mp4", ".mov", ".webm", ".m4a")
    assert not [t for t in listed if t.startswith(("audio", "video")) or t in media]
    entry = client.post("/entries", json={"content": "a note"}).json()["id"]

    def upload(suffix):
        return client.post(f"/entries/{entry}/files", files={"file": (f"x{suffix}", b"x = 1", "application/octet-stream")})

    assert not [t for t in listed if t.startswith(".") and upload(t).status_code != 201]
    for suffix in media:
        assert upload(suffix).status_code == 415, suffix
