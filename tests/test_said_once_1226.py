"""Source text: a fact a Settings pane states is stated once; only the markup and the script say which lines show.

Web search said what leaves the computer in the pane's line and again under its
switch; a missing search model was said by the status line, the switch's hint and
a third note."""

from __future__ import annotations

from tests._app_js import frontend_text

SETTINGS = frontend_text("surfaces/settings.html")
MODELS = frontend_text("settings-models.js")


def test_what_web_search_sends_is_said_once_on_its_pane() -> None:
    pane = SETTINGS.split('data-surface="settings-websearch"', 1)[1].split('data-surface="', 1)[0]
    #: The pane's own line; the '?' card's row is the longer help behind it.
    assert pane.count("search words") == 2 and "Only your search words leave, never your notes." in pane


def test_the_engine_note_shows_only_while_it_installs() -> None:
    note = MODELS.split('$("builtin-embed-note")', 1)[1].split("\n    }\n", 1)[0]
    assert "builtin_embedding_installing" in note
    assert "builtin_embedding_installed" not in note and "semantic_turned_off" not in note
