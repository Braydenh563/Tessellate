"""Source text: layout and placement are measured in a browser the suite does not run (probe numbers below); the rule is held as its CSS or JS text. L384: on a phone Ask's header buttons share the title's line; only the
model picker takes a line of its own (measured at 390: three lines before,
two after; probe ask390.js)."""

from tests._app_js import index_html_text


def test_ask_actions_join_the_title_line_on_a_phone():
    """Source text. The rule moved with L-ui-modernisation-6953: Ask's head is a dock like every other page's, so the
    dock's fold does it (62px and one row at 390, was 108): the model picker goes into the dock's own menu, and the
    page has no phone rule of its own for its header."""
    ask = index_html_text().split('data-dock-name="ask"', 1)[1]
    assert ask.lstrip().startswith('data-dock-more="ask-more-menu"')
    arrange = ask[ask.index("dock-arrange") : ask.index("dock-actions")]
    assert 'id="ask-feature-model"' in arrange
