"""A companion on its way to a peek is whole; it tucks in when it arrives.

INBOX 1300 C01, the owner: "If I throw the companion or atlas across the
screen and it lands on a ui element but then it decides to fall through to
peep over the bottom bar, it does the peak animation first so it gets cut
in half and then falls like that to the bottom bar."

`nameMarkBuddyLegsNow` runs here in node as written; the move in a browser
is `scratchpad/ui-sweeps/peektravel.js` (in git at d4dbd2f).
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


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 2]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_peek_waits_for_arrival():
    js = _fn("nameMarkBuddyLegsNow") + (
        "console.log(JSON.stringify(["
        "nameMarkBuddyLegsNow({legs:'peek'}, true),"
        "nameMarkBuddyLegsNow({legs:'peek'}, false),"
        "nameMarkBuddyLegsNow({legs:''}, true),"
        "nameMarkBuddyLegsNow({}, false)]));"
    )
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["", "peek", "", ""]


def test_move_tucks_in_after_the_way():
    body = _fn("nameMarkBuddyMoveTo")
    assert "buddy.dataset.legs = nameMarkBuddyLegsNow(spot, travels)" in body
    assert 'buddy.dataset.legs = spot.legs || "";' not in body.split("nmb.legsTimer = setTimeout")[0]
    # The tuck is armed after the way is chosen, at the end of its animation,
    # and only for the spot it was armed for.
    after = body.split("nameMarkBuddyGo(buddy, dx, dy")[1]
    assert "nmb.legsTimer = setTimeout" in after
    assert "getComputedTiming" in after
    assert "nmb.spot === spot" in after
    assert body.index("clearTimeout(nmb.legsTimer)") < body.index("nameMarkBuddyLegsNow(")


def test_the_tuck_waits_for_the_figure_to_let_go_of_its_translate():
    # companionentry's 38px snap (1 in 5 on CI): the timer set the peek's sink
    # while the glide's lean on the char still held `translate`, so the sink's
    # transition never started and the figure dropped 38px in one frame when
    # the lean ended. The tuck waits for the body's own move as well as the
    # way, and for both to have finished, not just for the clock.
    after = _fn("nameMarkBuddyMoveTo").split("nameMarkBuddyGo(buddy, dx, dy")[1]
    tuck = after[after.index("if (buddy.dataset.legs !== (spot.legs") :]
    tuck = tuck[: tuck.index("\n", tuck.index("nmb.legsTimer = setTimeout"))]
    assert "[nmb.anim, nmb.hopAnim]" in tuck
    assert "Promise.allSettled(" in tuck and ".finished" in tuck


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_a_tuck_under_a_moving_figure_adds_its_own_eased_sink():
    # Chrome starts no transition on `translate` while an animation moves it
    # (the settle-in's added bob at arrival), so the sink went in one frame.
    # It replaces, never adds: an added animation is never composited and takes the whole
    # figure off the compositor (tests/test_atlas_composite_1101.py).
    js = "const nmb = { edgeLine: 72 };\nconst NMB_CURVE = { launch: 'ease-out' };\nclass CSSTransition {}\n" + _fn("nameMarkBuddyTuck") + (
        "const runs = (moving) => { const played = []; const char = {"
        " getAnimations: () => moving ? [{ effect: { getKeyframes: () => [{ translate: '0 1px' }] } }] : [new CSSTransition()],"
        " animate: (f, o) => played.push([f[0].translate, f[1].translate, o.duration, o.composite]) };"
        " const buddy = { dataset: {} }; nameMarkBuddyTuck(buddy, char, 'peek'); return [buddy.dataset.legs, played]; };"
        "const buddy = { dataset: {} }; nameMarkBuddyTuck(buddy, null, '');"
        "console.log(JSON.stringify([runs(true), runs(false), buddy.dataset.legs]));"
    )
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [
        ["peek", [["0px 0px", "0px 38px", 240, None]]],
        ["peek", []],
        "",
    ]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_the_way_out_of_a_peek_starts_from_where_it_was_sunk():
    # companionentry on CI: 829 to 791 in one frame. The sweep now leaves a peek on every run.
    js = "let still = false; const nameMarkBuddyNoTravel = () => still;\n" + _fn("nameMarkBuddyOffRest") + (
        "const off = (legs, underway) => nameMarkBuddyOffRest({ dataset: { legs } }, underway);"
        "const out = [off('peek', false), off('', false), off('', true)]; still = true;"
        "console.log(JSON.stringify([...out, off('peek', false)]));"
    )
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, False, True, False]
