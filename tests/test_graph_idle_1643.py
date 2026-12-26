"""INBOX 1643: an idle graph asks for no frames ("raf 439ms on graph:
gcRequestDraw 54 calls/s" for 10 s). Measured in the app by Playwright: 0 calls,
0 draws and 0 rAF callbacks a second 12 s after the layout settled, at 36 and
336 notes; the stuck state itself did not reproduce, so the guard is structural:
every frame the draw asks for itself (a hover ease, a fade, a glide, a fade-in,
a composed hover frame) counts toward one bound, and a request from outside the
draw starts the count again."""

from __future__ import annotations

import json
import subprocess

from tests._js_scope import gc_frame, canvas_text


def _fn(src: str, name: str) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n}\n", start)]


def test_the_draw_loop_rearms_only_on_motion_and_is_bounded():
    src = canvas_text()
    assert "gcRequestDraw.selfCap = 300;" in src
    draw = gc_frame(src)
    # All four things a frame asks for itself count; none is exempt.
    assert "if (easing || fading || gliding || s.bornPending) {" in draw
    assert "!gliding && !s.bornPending) {" not in draw
    tail = draw[draw.index("s.selfFrames = (s.selfFrames || 0) + 1;") :]
    stop = tail.index("s.selfFrames > gcRequestDraw.selfCap")
    # The bound is checked before any self-request, and the requests are
    # still guarded by the motion flags (no unconditional re-arm).
    assert stop < tail.index("gcRequestDraw(s, true)") < tail.index("gcRequestDraw(s);")
    assert "else if (easing || fading || gliding || s.bornPending) gcRequestDraw(s);" in tail
    assert "if (cheap && (easing || busy)) gcRequestDraw(s, true);" in tail


def test_the_composed_hover_frame_counts_toward_the_same_bound():
    composed = _fn(canvas_text(), "gcDrawComposed")
    assert "if (moving) gcRequestDraw.own(s);" in composed, "counted: the run is below"
    assert "gcRequestDraw(s, true)" not in composed, "and nothing in it asks uncounted, its settle timer included"


def test_an_outside_request_starts_the_count_again():
    fn = _fn(canvas_text(), "gcRequestDraw")
    assert "if (!s.drawAsking) s.selfFrames = 0;" in fn
    # The only callers that raise the flag are the draw itself: the frame's end,
    # the one counted door (`gcRequestDraw.own`) and the label frame (L-graph-88: it asked as an
    # outside request and its chain was never bounded).
    src = canvas_text()
    assert src.count("s.drawAsking = true;") == 3


def test_a_timer_the_draw_set_cannot_redraw_an_idle_map_for_ever():
    """The settle and rest timers asked as an outside request, so each set the count back to nothing: a rebuild that kept
    starting again drew at 28 to 42 frames a second for as long as Graph was open (L-general-6359). Run in node."""
    src = canvas_text()
    ask = src[src.index("gcRequestDraw.selfCap = 300;") :]
    ask = ask[: ask.index("//: **The minimap rides the draw's frame.**")]
    script = (
        """
const gcTab = null, gcTabHidden = () => false, gcNoteDrawCost = () => {}, graphMinimapFrame = () => {};
let graphMinimapProjection = null, due = [], draws = 0;
const requestAnimationFrame = (run) => due.push(run);
const gcDraw = (s) => { draws += 1; due.push(() => gcRequestDraw.own(s)); }; //: a frame whose settle timer always asks again
"""
        + ask
        + """
const s = { ctx: {} }, idle = () => { for (let n = 0; n < 5000 && due.length; n++) due.shift()(); return draws; };
gcRequestDraw(s); const alone = idle();
draws = 0; gcRequestDraw(s); console.log(JSON.stringify([alone, idle()]));
"""
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [301, 301], "it stops by itself, and a press or a move starts it again"
    for timer in ("_holdTimer", "_restTimer", "_lingerTimer"):
        assert "gcRequestDraw.own(s)" in src[src.index(f"s.{timer} = setTimeout(") :].split("\n", 1)[0], timer
