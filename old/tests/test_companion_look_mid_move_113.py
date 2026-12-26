"""L-general-113: the look does not step the companion aside while a poof is still carrying it.

The owner (2026-12-05): "in-app companion is stuck moving a little left to right in the bottom corner getting larger
and then smaller and looks like it is jumping", on the chat dock over the Ask/Agent pill. Reproduced at 1440x900
by forcing a 0.75 peek over the pill (the scratch `repro.js`, TUCK=1244 FIT=0.75): the look found the pill under
the drawn face and the move set off as a poof (`nmb-poofing`, no `nmb-walking` yet). The next looks read the face
where it was still drawn and the shape where it was going, found that place clear, and asked for a beat a quarter
second on; each beat moved it again and each move restarted the poof from where it stood: 6 moves in 1.5s with the
figure held at x 1244, its size easing 0.75 to 1, 281 ms/s of main thread. `nameMarkBuddyCheck` runs here in node
as written, with the page around it stubbed.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

PLACE = frontend_text("avatars-place.js")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    start = PLACE.index(f"function {name}(")
    return PLACE[start : PLACE.index("\n}\n", start) + 2]


def _look(classes: list[str], anim: str) -> dict:
    """One look, the figure drawn over the pill while `nmb` already holds the clear place it is going to."""
    script = "\n".join(
        [
            f"const CLASSES = new Set({json.dumps(classes)});",
            "const buddy = { hasAttribute: () => false, classList: { contains: (c) => CLASSES.has(c) },",
            "  matches: (sel) => sel.split(',').some((s) => CLASSES.has(s.trim().slice(1))) };",
            "const document = { getElementById: () => buddy, body: { childElementCount: 9 } };",
            "const innerWidth = 1440, innerHeight = 900;",
            "const log = { moves: [], timers: [] };",
            "const setTimeout = (fn, ms) => { log.timers.push([fn.name, ms]); return 1; };",
            "const clearTimeout = () => {};",
            f"const nmb = {{ tab: 'chat', x: 884, y: 791, pose: 'sit', legs: 'peek', moves: 5, spot: {{ kind: 'bar' }}, anim: {{ playState: {json.dumps(anim)} }}, pageAt: 0 }};",
            "const nmbFollow = { scrollAt: -1e9 };",
            "const PILL = { left: 1258, top: 846, right: 1352, bottom: 874 };",
            "const nameMarkBuddyBehindCover = () => false, nameMarkBuddyMenuOpen = () => false, nameMarkBuddyTab = () => 'chat';",
            "const nameMarkBuddySupported = () => true, nameMarkBuddyIndexReset = () => {}, nameMarkBuddyPerchGone = () => {};",
            "const nameMarkBuddyFaceControls = () => [PILL];",
            "const nameMarkBuddyNear = () => [], nameMarkBuddyObstacles = () => [PILL], nameMarkBuddyYoursObstacles = (b) => b;",
            "const nameMarkBuddyHits = () => false, nameMarkBuddyStepAside = (here) => here;",
            "const nameMarkBuddyCrowd = () => {};",
            "const nameMarkBuddyMoveTo = (b, spot) => log.moves.push(spot.x);",
            "function queueNameMarkBuddyCheck() {}",
            "function nameMarkBuddyBeat() {}",
            #: The churn hold (L-ui-modernisation-317) has its own test; here it has already held.
            "function nmbChurnGate() { return true; } function nmbChurnClear() {}",
            _fn("nameMarkBuddyUnplaced"),
            _fn("nameMarkBuddyCheck"),
            "nameMarkBuddyCheck();",
            "console.log(JSON.stringify({ counted: nmb.moves - 5, moves: log.moves, timers: log.timers, why: nmb.moveWhy || '' }));",
        ]
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_a_look_on_a_poof_asks_again_later_and_moves_nothing():
    got = _look(["nmb-poofing"], "running")
    assert got["counted"] == 0 and got["moves"] == [] and got["why"] == "", got
    assert ["nameMarkBuddyBeat", 250] not in got["timers"], "no quarter-second beat to move it again mid-poof"
    assert got["timers"] == [["queueNameMarkBuddyCheck", 300]], "the look comes back once the move has landed"


@needs_node
def test_a_look_on_a_walk_still_waits_as_before():
    assert _look(["nmb-walking", "nmb-poofing"], "running")["timers"] == [["queueNameMarkBuddyCheck", 300]]


@needs_node
def test_landed_over_a_control_the_look_still_acts():
    got = _look([], "finished")
    assert got["counted"] == 1 and got["why"] == "covering a control"
    assert ["nameMarkBuddyBeat", 250] in got["timers"], "with no clear place along its edge the next beat comes soon"


def test_the_beat_waits_for_a_poof_too():
    """Source text: the beat reads the whole page (afterClean, the chooser, the glue) and no harness runs it; the
    measured run is the forced 0.75 peek above, where a beat mid-poof restarted the move as the look's beat did."""
    body = _fn("nameMarkBuddyBeat")
    assert 'buddy.matches(".nm-buddy-dragging, .nmb-walking, .nmb-poofing, .nmb-sizing")' in body
