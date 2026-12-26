"""Source text: `nmb.waveRest` is read out of avatars-notice.js and run in node with fakes, because the file needs the
companion's page to load whole; the frame and the timer are fakes, so the order of the read is what is asserted.

Forced layouts in the companion's timers (L-general-439, the owner's lag log of 2026-12-12): `bundle.js setTimeout
234ms (forced layout 218)` on Notes as the wave at the pointer began. The wave's timer called `nameMarkBuddyAct`
directly, and the act's hand-over (`nameMarkBuddyBlend`) reads every part, so a timer landing between the page's
writes and its frame laid the whole page out inside the read (wave.js on a dirty Notes page: 381 and 129 ms forced
in the bare timer, 0 through `nmb.afterCalm`). Every other act a timer starts goes through `afterClean` or `afterCalm`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTICE = (ROOT / "frontend" / "js" / "avatars-notice.js").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _wave_rest() -> str:
    i = NOTICE.index("nmb.waveRest = (x, y) => {")
    return NOTICE[i : NOTICE.index("\n  };\n", i) + 5]


@needs_node
def test_the_wave_at_the_pointer_starts_on_a_page_a_frame_has_drawn() -> None:
    """Driven in node: the timer only asks for a clean frame; the act starts when that frame's callback runs, and a
    newer rest of the pointer replaces a wave already waiting for its frame, as the cleared timer would."""
    code = (
        r"""
const timers = []; const frames = []; const acts = [];
const setTimeout = (fn) => (timers.push(fn), timers.length); const clearTimeout = () => {};
const nmb = { act: "", pose: "stand", afterCalm: (fn) => frames.push(fn) };
const buddy = { classList: { contains: () => false } };
const document = { getElementById: () => buddy, hidden: false };
const nameMarkBuddyStill = () => false, nameMarkBuddyActOff = () => false, nameMarkBuddyHeadAt = () => [100, 100, 1];
const nameMarkBuddyAct = (act) => acts.push(act);
"""
        + _wave_rest()
        + r"""
nmb.waveRest(110, 110);
timers.shift()();
const inTimer = acts.length;
frames.shift()();
const inFrame = acts.slice();
nmb.waveAt = 0; acts.length = 0;
nmb.waveRest(110, 110); timers.shift()();
nmb.waveRest(120, 120);
frames.shift()();
const stale = acts.length;
timers.shift()(); frames.shift()();
process.stdout.write(JSON.stringify({ inTimer, inFrame, stale, fresh: acts }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {
        "inTimer": 0,
        "inFrame": ["wavepointer"],
        "stale": 0,
        "fresh": ["wavepointer"],
    }
