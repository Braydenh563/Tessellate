"""Source text: Ctrl+Enter and Ctrl+S save everywhere a note is saved (L-ui-modernisation-329)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_capture_form_fields_all_take_ctrl_enter() -> None:
    js = frontend_text("settings-wiring.js")
    assert 'for (const id of ["entry-title", "entry-content", "entry-tags"]) {' in js


def test_capture_card_takes_both_chords() -> None:
    js = frontend_text("capture-card.js")
    assert 'event.key.toLowerCase() === "s") && (event.ctrlKey || event.metaKey)' in js
    assert 'title: "Save (Ctrl+Enter or Ctrl+S)"' in js
