"""Source text: the head's buttons are added in the browser; counted in the running app (CHANGELOG, L-chat-721).

L-chat-721: one minimise button on a panel head, however often the panel opens.

Measured before the fix: "Start from a template" opened four times held four
reset, four push and four minimise buttons (minus at x 912, 948, 984, 1020).
A sheet's card is built again on each open around the same head, so the state
`panelAdopt` keeps for the card was new each time and the head was dressed
again; the older buttons still pointed at cards that were gone, which is why
"the one on the left doesnt work properly".
"""

from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend/js/panel-movable.js").read_text(encoding="utf-8")


def test_a_head_dressed_again_first_loses_the_buttons_of_the_card_before():
    adopt = JS[JS.index("function panelAdopt(panel) {") : JS.index("panelHeadSettle(panel, st);")]
    clear = 'head?.querySelectorAll(".panel-reset, .panel-push, .panel-min").forEach((old) => old.remove());'
    assert clear in adopt
    assert adopt.index(clear) < adopt.index('btn.className = "icon-only ghost small dialog-head-btn panel-reset";')
