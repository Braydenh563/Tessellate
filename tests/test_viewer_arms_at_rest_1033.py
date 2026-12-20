"""Source text: the drawn arm needs a rig in a browser, which `scratchpad/ui-sweeps/viewerpose.js` measures; this pins the wiring. The large view opens with the arms at the float's rest, not the hang's raised pose (L-world-class-1033).

`scratchpad/ui-sweeps/viewerpose.js`: opened from a hang, the arms read 159 and -158 degrees at 300 ms against a
rest of 28 and -50, and fell for a second at the 200 degrees a second cap. The visit's `settle` finished the limbs'
transitions and set `rig.fresh`, so the next rig frame is not live and snaps its joints to what `rig.reads` holds;
but `reads` was taken in the hang, and the look that refreshes it runs a frame later. The settle now drops the
stale reads, so that frame takes its own look (a clean style, after the finishes) and snaps to the float's rest.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MENU = (ROOT / "frontend" / "js" / "companion-menu.js").read_text(encoding="utf-8")


def test_the_visit_settle_drops_reads_taken_in_the_perch_pose() -> None:
    start = MENU.index("const settle = () => {")
    settle = MENU[start : MENU.index("nmb.visit.settle = settle;", start)]
    rig = settle[settle.index("box.atlasRig") :]
    assert "box.atlasRig.fresh = true;" in rig
    assert "box.atlasRig.reads = null;" in rig, "the frame that snaps would otherwise snap to the hang's reads"
    assert rig.index("reads = null") < rig.index("atlasRigWake(box)")
