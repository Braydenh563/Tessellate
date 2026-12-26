"""L-world-class-928: the timer's look at rest is not repeated over a page that did not change.

companionperf (KINDS=off,atlas) failed about 1 run in 3: the figure's ten-second perch look (`nmbTick`) sampled the
face (five hit tests) and read the obstacles inside the 4s idle window, 17 to 34 ms at 4x CPU in a profile of that
window (CI: 16.3 ms/s of script against 2.6 with the companion off, budget 0.2 ms a frame). The look's own "clear a
moment ago" guard lasted 600 ms, so the ten-second one never met it. `nameMarkBuddyCheck` runs here in node as written.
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


def _look(*, idle: bool, age_ms: int, written: bool = False) -> int:
    """Face reads made by one look, `age_ms` after a clear look at the same place; `idle` = asked by the timer alone."""
    script = "\n".join(
        [
            "const buddy = { hasAttribute: () => false, classList: { contains: () => false }, matches: () => false };",
            "const document = { getElementById: () => buddy, body: { childElementCount: 9 } };",
            "const innerWidth = 1440, innerHeight = 900;",
            "let now = 100000; const performance = { now: () => now };",
            "const setTimeout = () => 1, clearTimeout = () => {};",
            "const same = '884|791|sit|peek|1440x900|9';",
            f"const nmb = {{ tab: 'chat', x: 884, y: 791, pose: 'sit', legs: 'peek', spot: {{}}, pageAt: {99000 if written else 0}, contentAt: {99000 if written else 0},",
            f"  lastClear: {{ same, at: now - {age_ms} }}, idleLook: {'now - 50' if idle else '0'} }};",
            "const nmbFollow = { scrollAt: -1e9 };",
            "const NMB_IDLE_LOOK_MS = 60000;",
            "let reads = 0;",
            "const nameMarkBuddyBehindCover = () => false, nameMarkBuddyMenuOpen = () => false, nameMarkBuddyTab = () => 'chat';",
            "const nameMarkBuddySupported = () => true, nameMarkBuddyIndexReset = () => {}, nameMarkBuddyPerchGone = () => {};",
            "const nameMarkBuddyAsleep = () => false;",
            "const nameMarkBuddyWordsMove = () => false;",
            "const nameMarkBuddyFaceControls = () => { reads += 1; return []; };",
            "const nameMarkBuddyNear = () => [], nameMarkBuddyObstacles = () => [], nameMarkBuddyYoursObstacles = (b) => b;",
            "const nameMarkBuddyHits = () => false, nameMarkBuddyStepAside = (here) => here;",
            "const nameMarkBuddyMoveTo = () => {}; function queueNameMarkBuddyCheck() {} function nameMarkBuddyBeat() {}",
            # L-ui-modernisation-317: the look's two layout moves go through a gate (tested on its own); this test is about the reads.
            "const nmbChurnClear = () => {}, nmbChurnGate = () => true;",
            "const nameMarkBuddyCrowd = () => {};",
            _fn("nameMarkBuddyAskAfresh"),
            _fn("nameMarkBuddyCoversOne"),
            _fn("nameMarkBuddyUnplaced"),
            _fn("nameMarkBuddyCheck"),
            "nameMarkBuddyCheck();",
            "console.log(JSON.stringify(reads));",
        ]
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_the_timers_look_over_an_unchanged_page_reads_nothing_for_a_minute():
    assert _look(idle=True, age_ms=10000) == 0


@needs_node
def test_the_timers_look_comes_back_after_a_minute():
    assert _look(idle=True, age_ms=61000) == 1


@needs_node
def test_a_look_asked_for_by_input_keeps_its_short_guard():
    assert _look(idle=False, age_ms=10000) == 1


@needs_node
def test_a_page_written_since_is_looked_at_even_on_the_timer():
    assert _look(idle=True, age_ms=10000, written=True) == 1


def test_the_timer_marks_only_a_look_it_asked_for_alone():
    tick = _fn("nmbTick")
    assert "nmb.idleLook = nmb.checkDue || toasting ? 0 : performance.now();" in tick
    assert tick.index("nmb.idleLook") < tick.index("nmb.checkDue = false")
