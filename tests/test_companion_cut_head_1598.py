"""INBOX 1598: a head its area has cut is not over what is under the cut, so the look does not set it down whole.

The owner: "I scrolled down and up on the ask subtab and the companion got carried to be cut off and floating at the
top of the screen". Reproduced at 1366x768 (a pixel diff of the top bar with the companion hidden and shown,
scratchpad `askscroll.js`): perched on a matching-records card in the Ask sub-tab, scrolled down until the card was
out of sight and back up. The card came into view under the sticky sub-tab strip with the head behind the bars
(the shutter had it cut at y=96). A moment after the scroll stopped, `nameMarkBuddyCheck` counted the top bar's tabs
as covered by the figure's whole drawn box, stepped it aside, and the move placed it again with a band widened to
the head: Atlas stood whole at y=2, 44px of it over the top bar, over "Library" and its neighbours.
The look now skips controls wholly above the clip line. It was the band's top as a scroll-linked shutter had brought
it down; riding in the area's content (L-general-173), the area and the bars that stick in it hide what is above the
top of what is seen of the area, so that is the line.
"""

from __future__ import annotations

import json
import shutil
import subprocess

from pathlib import Path

import pytest
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
AV = frontend_text("avatars.js")


def _fn(name: str, src: str = AV) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n}\n", start) + 2]


def _seen_top() -> float:
    """The top of what is seen of a ridden area, as `nameMarkBuddyBand` works it out, for the measured ride."""
    script = (
        """
const NMB_STRIP_PX = 48;
const strip = { getBoundingClientRect: () => ({ height: 42, left: 0, right: 1366 }) };
const scroller = {};
const el = { previousElementSibling: strip, parentElement: scroller };
const boxes = new Map([[scroller, { top: 54, bottom: 740, height: 686 }], [el, { left: 300, right: 700 }]]);
const nmb = { place: { rect: (n) => boxes.get(n) } };
const nameMarkBuddyLedges = () => ({ top: { bottom: 54 }, bottom: { top: 740 } });
const getComputedStyle = (n) => (n === strip ? { position: "sticky", top: "0px" } : { position: "static", top: "auto" });
const document = { body: null };
"""
        + _fn("nameMarkBuddyBand")
        + "console.log(JSON.stringify(nameMarkBuddyBand(scroller, el).lo));"
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_clip_line_is_the_top_of_what_is_seen_of_the_area() -> None:
    # The measured ride at 1366x768 on a record card: the area's top 54 under the top bar, the sticky sub-tab
    # strip ending at 96. A head above 96 is behind the strip or cut by the area, whatever the scroll.
    assert _seen_top() == 96


def test_the_look_for_a_covered_control_leaves_out_what_the_clip_line_has_cut() -> None:
    check = _fn("nameMarkBuddyCheck")
    assert "const clipOf = (r) => (r && Number.isFinite(r.lo) ? r.lo : -Infinity);" in check and "const cut = clipOf(ride);" in check, "the clip line is the top of what is seen"
    # Measured with the ride, from the bars and the strips that stick in the area.
    box = _fn("nameMarkBuddyRideBox")
    assert "const { lo, hi } = nameMarkBuddyBand(r.el, nmb.glue?.el);" in box and "r.lo = lo;" in box
    assert "boxes.filter((box) => box.bottom + 4 > cut)" in check, "a control wholly above it is not covered by what is drawn"
    # Both lists the look uses (the ones near its shape, then every one on the tab) go through it.
    assert "nameMarkBuddyCoversOne(tab, yours)" in check and "yours(nameMarkBuddyNear(" in _fn("nameMarkBuddyCoversOne")
    assert "yours(nameMarkBuddyObstacles(tab))" in check and "const yours = (boxes) => seen(" in check
