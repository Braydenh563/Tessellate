"""L-chat-859: the newest streamed lines are never left under the composer dock.

The live renderer paints the answer on a short timer, after the delta that
asked for it. The pin to the bottom ran only on the delta (`chatScrollToEnd`,
one write per frame), so a paint that landed after that frame had nothing to
pin it: with a slow model the newest paragraph sat 76 to 153px below the
pane's bottom edge, under the dock, until the next token. Measured with a
streamed reply sending one paragraph per 700 ms (`api.stream` stubbed in the
page, the pane's distance from its end sampled every 50 ms): 102 of 352
samples were more than 2px short of the end, maximum 153px. The paint now
asks for the pin itself.
"""

from __future__ import annotations

import re

from tests._app_js import with_pieces


def test_every_live_answer_paint_pins_the_pane_to_its_end():
    source = with_pieces("chat-turn.js")
    hook = re.search(r"paintHooks\.afterAnswerPaint\s*=\s*(.+?)\n", source, re.S)
    assert hook, "chat-turn.js no longer sets the live-paint hook"
    body = hook.group(1)
    assert "chatScrollToEnd" in body, "a live answer paint must re-pin the chat pane (L-chat-859)"
    assert "placeLiveCitations" in body
