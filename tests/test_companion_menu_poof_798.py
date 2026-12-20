"""Source text: the race needs a loaded browser; the sweep companionmenu.js (HARD_SIZES=1280x800@1.5) is the behaviour check.

A right-click on the companion mid-poof opens its menu (L-general-798, CI on PR 391).

companionmenu.js "right-click mid-poof" failed about 3 runs in 10 under load: the press went to the page
behind the figure, whose face answered `pointer-events: none` for two reasons, both fixed here.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_a_move_clears_the_far_mark_at_once():
    js = (JS / "avatars-travel.js").read_text(encoding="utf-8")
    at = js.index("K.nameMarkBuddyGo(buddy, dx, dy, spot, poseChanged, was, underway);")
    assert "K.nameMarkBuddyPointer?.mark();" in js[at : at + 900]


def test_its_own_menu_row_is_not_something_to_dodge():
    js = (JS / "avatars-world.js").read_text(encoding="utf-8")
    at = js.index("function nameMarkBuddyAttention()")
    assert "!nmb.menu?.contains(el)" in js[at : at + 900]
