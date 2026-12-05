"""A reminder that names a person or topic brings its last related notes when it fires (L-general-11).

The route's behaviour is pinned by tests/test_reminder_brief.py. Both branches
built this row; the PR 224 merge kept the version that matches only names the
notebook knows (entities and tags), so a reminder that names nothing gets an
empty brief (`test_nothing_named_gives_an_empty_brief`) rather than a
keyword search's guesses. This file keeps the fire toast's side.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_fire_toast_offers_the_brief():
    text = frontend_text("reminder-notify.js")
    assert "/brief" in text
    assert "openNoteEditor" in text
