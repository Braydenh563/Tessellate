"""The Boards list's floating New button is not drawn over an open board.

On a phone `wb-boards-new` floats in `#library-view-whiteboard`, the section
that also holds the canvas, and it sat over the rail's "All tools": a finger
could not open the board's tools (`scratchpad/ui-sweeps/wbphone.js`), and the
maps tour dropped its second card (`toursteps.js`).
"""

from tests._css_paths import css_text


def test_the_floating_new_button_hides_while_a_board_is_open():
    css = css_text()
    rule = "#wb-canvas-view:not(.hidden) ~ .dock-fab"
    assert rule in css
    body = css.split(rule, 1)[1].split("}", 1)[0]
    assert "display: none" in body
