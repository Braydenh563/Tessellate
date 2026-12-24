"""Source text: the Ask mode memory is a pref list read by the lazy documents-ai.js; no browser runs here."""
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "frontend/js/documents-ai.js").read_text()


def test_ask_mode_is_kept_per_device_not_per_session():
    assert 'prefs.json("docAiAskDocs"' in JS
    assert "new Map()" not in JS.split("docAiModes")[1][:60]


def test_the_list_is_capped_and_edit_removes_the_id():
    assert ".slice(-100)" in JS
    assert 'mode === "ask" ? [...rest, id]' in JS
