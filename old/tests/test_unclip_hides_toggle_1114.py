"""A card that fits its clamp hides its Show more, it does not remove it (L-general-1114).

The clamp settle (`noteClampFit`) unclips every fitting card in the frame the
list was built. Removing the toggle, a child of the card, made the browser
restyle every later sibling's subtree (adjacent-sibling rules over the card's
children): on a switch to cards at 2,000 notes, 4x CPU, a second style pass
of 1,721 elements, 48 to 94 ms, before the frame could paint. Measured in the
page on 22 cards: removing the toggles restyled 1,036 elements, `hidden` 134.
The `[hidden]` rule (02-chat-graph.css) is `display: none !important`, so the
toggle is gone from layout and from the accessibility tree all the same.
Every reader that asks whether a card has a Show more skips a hidden one.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text

CARD = frontend_text("js/entry-card.js")


def _unclip() -> str:
    m = re.search(r"content\.unclip = \(\) => \{(.*?)\n      \};", CARD, re.S)
    assert m, "content.unclip is gone from entry-card.js"
    return m.group(1)


def test_unclip_hides_the_toggle_and_keeps_it_in_the_card() -> None:
    body = _unclip()
    assert "toggle.hidden = true" in body
    assert "toggle.remove()" not in body


def test_unclip_draws_the_text_again_only_when_it_changes() -> None:
    assert "if (foldBlankLines(body) !== body) fillContent();" in _unclip()


def test_readers_of_a_cards_show_more_skip_a_hidden_one() -> None:
    for path, needle in (
        ("js/entry-menu.js", 'row.querySelector(".entry-more:not([hidden])")'),
        ("js/reveal-targets.js", 'querySelector(":scope > .entry-more:not([hidden])")'),
    ):
        assert needle in frontend_text(path), f"{path} must skip a hidden Show more"
