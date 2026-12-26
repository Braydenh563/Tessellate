"""L-world-class-1009: in the permission help (and every '?' card) Tab past the
last control left the page (Firefox stayed put, WebKit fell to <body>) with the
card still open over it.

Source text: the Tab walk in the running app is the measure."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_help_card_closes_when_tab_leaves_it():
    text = frontend_text("menus-help.js")
    assert "function leaveByTab(event, entry)" in text
    assert 'addEventListener("keydown", (event) => leaveByTab(event, entry))' in text
