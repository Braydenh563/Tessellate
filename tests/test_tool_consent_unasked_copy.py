"""Source text: the card's wording for an unasked write is in the page's script, which no Python test runs (L-chat-818)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_card_reads_unasked_in_plain_words():
    js = frontend_text("js/tool-consent.js")
    assert "Atlas suggests this; you did not ask for it." in js and "event.unasked" in js
