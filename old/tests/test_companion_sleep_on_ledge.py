"""The companion does not sleep in mid-air (the owner: "the companion is
sleeping while floating?"). Hanging by one hand, floating, leaning on a side or
with its perch gone, `nameMarkBuddyToBed` sends it down to the bottom bar first
(measured at 1440x900 on Graph: asleep hanging at y=39 before, standing on the
bar with its feet line 863 on the bar's top 863 after). Runs it in node as written."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

AV = frontend_text("avatars.js")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 2]


def _bed(pose: str, supported: bool = True, pinned: bool = False) -> dict:
    script = "\n".join(
        [
            "const NMB_FEET = 90, NMB_H = 92; const innerHeight = 900; let moved = null;",
            f"const nmb = {{ x: 700, y: 39, pose: '{pose}', pinned: {json.dumps(pinned)} }};",
            f"const nameMarkBuddySupported = () => {json.dumps(supported)};",
            "const nameMarkBuddyLedges = () => ({ bottom: { top: 863 } });",
            "const nameMarkBuddyDrop = (x, y) => ({ x, y, pose: 'stand', legs: '' });",
            "const nameMarkBuddyMoveTo = (buddy, spot) => { moved = spot; };",
            _fn("nameMarkBuddyToBed"),
            "const went = nameMarkBuddyToBed({}); const again = nameMarkBuddyToBed({});",
            "console.log(JSON.stringify({ went, again, moved }));",
        ]
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
@pytest.mark.parametrize("pose", ["hang", "float", "lean"])
def test_in_the_air_it_goes_to_the_floor_first(pose):
    out = _bed(pose)
    assert out["went"] and out["moved"]["y"] == 863 - 90 + 1 and out["moved"]["kind"] == "bar"
    assert not out["again"]  # once a minute at most


@needs_node
def test_a_lost_perch_goes_and_a_good_one_or_your_pin_stays():
    assert _bed("sit", supported=False)["went"]
    assert not _bed("stand")["went"]
    assert not _bed("hang", pinned=True)["went"]


def test_both_ways_into_sleep_ask():
    """Source text: the tick asks before the sleep class goes on, and the look after a move asks of a sleeper."""
    tick = _fn("nameMarkBuddyTick")
    assert "if (nameMarkBuddyToBed(buddy)) return true;" in _fn("nameMarkBuddyDropOff")
    assert tick.index("nameMarkBuddyDropOff(buddy)") < tick.index('buddy.classList.add("nmb-sleep")')
    assert 'contains("nmb-sleep") && nameMarkBuddyToBed(buddy)' in _fn("nameMarkBuddyUnplaced")
    assert "if (nameMarkBuddyUnplaced(buddy)) return;" in _fn("nameMarkBuddyCheck")
