"""Audit a3: Enter in the graph card's Tags box did nothing (only Ctrl+Enter or
the Save button). Intent kept (owner, 2026-12-22, the tags are chips): Enter
with a word typed makes its chip, and Enter in the empty field saves the card.
What Enter does is run in tests/test_graph_card_rows_1222.py; this holds the card to it."""

from tests._app_js import with_pieces


def test_enter_in_the_empty_tag_field_saves_the_card() -> None:
    js = with_pieces("graph.js")
    body = js[js.index("function renderGraphPopupProps(") :][:1500]
    assert "done: () => graphPopupIsDirty() && saveGraphPopup()," in body
