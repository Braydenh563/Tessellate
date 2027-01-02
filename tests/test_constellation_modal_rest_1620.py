"""INBOX 1620 f: the Dashboard constellation does not draw behind a modal.

At 4x CPU the 112 to 288 ms after a Dashboard or Settings press was the next
frame's render with the sketch drawing under the dialog. Measured with
`scratchpad` probe small3 (bgArt on, 4x CPU, Settings open): `draw` calls a
second behind the modal 30 before, 0 after. The check is one query per frame
in `p.draw`, which rests the loop; no new observer (wake-source ratchet).
"""

from __future__ import annotations

import re
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "dash-art.js").read_text(encoding="utf-8")


def _draw() -> str:
    match = re.search(r"p\.draw = \(\) => \{.*?\n      \};", SRC, re.S)
    assert match, "p.draw is gone from dash-art.js"
    return match.group(0)


def test_the_loop_rests_while_a_modal_is_open():
    body = _draw()
    rest = body.index("rest();")
    # L-general-1764 moved the check into `artShouldRest`, which the draw calls before it rests or draws.
    # The live list of the modals since 2026-12-26: the search of the page was a fifth of every frame's script
    # (tests/test_constellation_live_1222.py opens one).
    rule = SRC[SRC.index("function artShouldRest("):][:700]
    assert "artCovered(holder)" in rule and 'getElementsByClassName("modal-overlay")' in rule and "querySelector" not in rule
    assert "artShouldRest(" in body[:rest], "the modal check must come before the rest"
    assert body.index("artShouldRest(") < body.index("paint("), "nothing is drawn before the check"


def test_a_rest_is_ended_by_attention_not_by_a_new_observer():
    assert "new MutationObserver" not in SRC
