"""Source text: the reads happen in a browser frame, which a Python test cannot time, so the call order is pinned.

The companion's control boxes are read while it is carried (lag-1109 row 13).

The release read was the first read after the drag: 49 to 119 ms at 4x, one
forced layout in `nameMarkBuddyControlsIn`, on the path to the landing. The
boxes are now read once the frame that drew the pick-up is done, and a throw
keeps what was read since the pick-up instead of dropping it (the observers
still drop it on any scroll, resize or change). Measured in
docs/roadmap/agent-remaining/w34-def1-1111.md.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
AV = frontend_text("avatars.js")


def test_the_pick_up_warms_the_boxes_after_the_class_is_drawn() -> None:
    assert re.search(
        r'buddy\.classList\.add\("nm-buddy-dragging"\);\s*\n\s*drag\.pickedAt = performance\.now\(\);\s*\n\s*nmb\.warmCovers\(\);',
        AV,
    )


def test_a_throw_keeps_the_boxes_read_since_the_pick_up_and_drops_older_ones() -> None:
    body = AV[AV.index("      if (thrown && !world) {\n        //: The tab's control boxes read since"):]
    body = body[: body.index("      //: The whole flight and where it comes down")]
    assert "nmb.covers?.at >= drag.pickedAt" in body
    assert "nameMarkBuddyIndexReset();" in body
    assert body.index("nameMarkBuddyIndexReset();") < body.index("nmb.covers = kept;")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_warm_read_runs_only_while_it_is_still_carried() -> None:
    fn = re.search(r"^nmb\.warmCovers = \(\) => \{.*?^\};", AV, re.S | re.M)
    assert fn, "nmb.warmCovers is gone from avatars.js"
    script = f"""
let carried = true;
const calls = [];
const document = {{ getElementById: () => ({{ classList: {{ contains: (c) => c === "nm-buddy-dragging" && carried }} }}) }};
globalThis.setTimeout = (fn) => fn();
const afterFrames = (fn, n) => {{ calls.push("frames " + n); fn(); }};
const nameMarkBuddyTab = () => "notes";
const nameMarkBuddyControlBoxes = (tab) => calls.push("boxes " + tab);
const nmb = {{}};
const nameMarkBuddyWorld = null;
const nameMarkBuddyIndex = null;
//: The covers are fresh here (wc-lane-cp: a warm read in flight drops covers only once they are near their age limit).
nmb.coversCool = () => false;
{fn.group(0)}
nmb.warmCovers();
carried = false;
nmb.warmCovers();
process.stdout.write(JSON.stringify(calls));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert out == '["frames 1","boxes notes","frames 1"]', out


def test_the_throw_world_is_read_while_carried_and_the_release_reads_nothing_1005() -> None:
    # L-general-1005 (the owner's log: release 7411ms, 7175 of it forced layout): the pointer-up was the first read after
    # the carry's writes, 36 to 81ms of ledge reads at 4x before the plan. The world is built with the boxes, kept while
    # they and the index are the ones it was made from, and the release uses it; the landing's boxes are read in idle time
    # and held (`nmb.place.read(spot, true)`), 86 to 107ms of forced layout at the landing at 4x before.
    world = frontend_text("avatars.js")
    assert "nmb.warmWorld = { tab, world, covers: nmb.covers, index: nameMarkBuddyIndex, at: performance.now() };" in world
    assert "w.covers === nmb.covers && w.index && w.index === nameMarkBuddyIndex" in world
    assert "let world = thrown && nmb.worldKept(nameMarkBuddyTab(), drag.pickedAt);" in AV
    throw = (ROOT / "frontend/js/companion-throw.js").read_text()
    assert "nmb.place.read(s, true);" in throw
    assert "nameMarkBuddyMoveTo(buddy, spot);\n    nmb.place.free(true);" in throw
    ride = (ROOT / "frontend/js/avatars-ride.js").read_text()
    assert "if (this.held && performance.now() - this.heldAt > 6000) this.free(true);" in ride
