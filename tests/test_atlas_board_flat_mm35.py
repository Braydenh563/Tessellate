"""Source text: the companion's board-gesture holds run in a browser frame loop, so each piece is lifted and run in node.

L-mindmap-35: the flat figure is not drawn ahead while a board pans or zooms under the companion.

mapperf.js (200 topics, 4x, BUDDY=atlas, PAN_PROFILE): a pan's start stirs the rest (`nameMarkBuddyBoardMoves`), the
rest holds the loops and asks for the picture ahead (`atlasTailCalm.flat.soon`), and the draw's 4 ms slices each read
computed style on a page the pan dirties every frame: 190 ms of the pan in `flat.copy` and `styleOf`, 96 ms more in its
first slice under `nmb.afterClean`. The picture is for a page scroll; a board gesture already holds the loops. So the
look waits a second while `data-board-moving` is on, as it does for a pointer passing (`data-atlas-pass`).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
FLAT = unwrapped((ROOT / "frontend" / "js" / "atlas-flat.js").read_text(encoding="utf-8"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

HARNESS = r"""
let clock = 0;
const timers = [];
const setTimeout = (fn, ms) => { timers.push({ fn, at: clock + (ms || 0), id: timers.length + 1 }); return timers.length; };
const requestIdleCallback = (fn) => setTimeout(fn, 50);
globalThis.requestIdleCallback = requestIdleCallback;
const advance = (ms) => {
  const end = clock + ms;
  for (;;) {
    const due = timers.filter((t) => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
    if (!due) break;
    clock = due.at;
    const fn = due.fn;
    due.fn = null;
    fn();
  }
  clock = end;
};
const attrs = {};
const buddy = { id: "nm-buddy", className: "", hasAttribute: (n) => n in attrs };
const document = { getElementById: (id) => (id === "nm-buddy" ? buddy : null), documentElement: { hasAttribute: () => false } };
const atlasTailCalm = { rest: { on: true }, scroll: { on: false }, flat: { ready: null, job: null, soonAt: 0 } };
const drawn = [];
atlasTailCalm.flat.still = () => true;
atlasTailCalm.flat.prepare = () => drawn.push(clock);
"""


def _soon() -> str:
    i = FLAT.index("atlasTailCalm.flat.soon = ")
    return FLAT[i : FLAT.index("//: Swap:", i)]


@needs_node
def test_the_picture_waits_for_a_board_gesture_to_end() -> None:
    code = HARNESS + _soon() + r"""
attrs["data-board-moving"] = "";
atlasTailCalm.flat.soon(buddy);
advance(3000);
const during = drawn.length;
delete attrs["data-board-moving"];
advance(1100);
process.stdout.write(JSON.stringify({ during, after: drawn.length }));
"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    got = json.loads(run.stdout)
    assert got == {"during": 0, "after": 1}, got


@needs_node
def test_with_no_gesture_the_picture_is_drawn_in_the_first_idle() -> None:
    code = HARNESS + _soon() + r"""
atlasTailCalm.flat.soon(buddy);
advance(100);
process.stdout.write(JSON.stringify(drawn));
"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == [50]


def _board_moves() -> str:
    from tests._app_js import frontend_text

    src = frontend_text("avatars.js")
    start = src.index("function nameMarkBuddyBoardMoves(")
    return src[start : src.index("\n}\n", start) + 3]


@needs_node
def test_the_board_mark_holds_from_the_press_to_the_gestures_end() -> None:
    # mapperf 200 topics at 4x, Atlas on: the press's first move came 380 ms after it, so the 250 ms mark lapsed in
    # between and a queued perch check read every control on the board (90 ms at the press). It holds until d3's end.
    code = HARNESS + r"""
const calls = [];
buddy.setAttribute = (n) => { attrs[n] = ""; calls.push("on"); };
buddy.removeAttribute = (n) => { delete attrs[n]; calls.push("off"); };
buddy.querySelector = () => null;
const clearTimeout = (id) => { const t = timers.find((x) => x.id === id); if (t) t.fn = null; };
const window = { atlasTailCalm: { rest: { stir: () => calls.push("stir"), soon: () => calls.push("soon") } } };
""" + _board_moves() + r"""
nameMarkBuddyBoardMoves();
advance(600);
const pressed = "data-board-moving" in attrs;
nameMarkBuddyBoardMoves();
nameMarkBuddyBoardMoves(true);
advance(240);
const ending = "data-board-moving" in attrs;
advance(20);
const ended = "data-board-moving" in attrs;
nameMarkBuddyBoardMoves(true);
advance(5000);
nameMarkBuddyBoardMoves();
advance(4100);
process.stdout.write(JSON.stringify({ pressed, ending, ended, calls }));
"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    got = json.loads(run.stdout)
    assert got["pressed"] and got["ending"] and not got["ended"], got
    # A late end with no gesture is nothing; a gesture whose end never comes is let go after its last frame.
    assert got["calls"] == ["on", "stir", "off", "soon", "on", "stir", "off", "soon"], got


@needs_node
def test_the_rig_waits_out_a_board_gesture_on_a_timer_not_every_frame() -> None:
    # mapperf 200 topics at 4x, Atlas on: the held rig asked for every frame of the pan to find it still held (42 ms of
    # `again` and `atlasMotionOK`); it looks again a fifth of a second on, and runs at the frame rate once the mark is off.
    src = (ROOT / "frontend" / "js" / "atlas-motion.js").read_text(encoding="utf-8")
    start = src.index("  atlasRigFrame.again = ")
    again = src[start : src.index("\n  };\n", start) + 5]
    code = r"""
const asked = [];
const setTimeout = (fn, ms) => (asked.push("timer:" + ms), 7);
const atlasRigWake = { after: () => (asked.push("frame"), 1) };
function atlasRigFrame() {}
atlasRigFrame.boardHeld = (b) => b.held;
""" + again + r"""
const held = { host: { held: true } }, free = { host: { held: false } }, bare = {};
atlasRigFrame.again(held); atlasRigFrame.again(free); atlasRigFrame.again(bare);
process.stdout.write(JSON.stringify({ asked, tokens: [held.raf, free.raf, bare.raf] }));
"""
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"asked": ["timer:200", "frame", "frame"], "tokens": [7, 1, 1]}

