"""The companion at rest costs what it shows (audit 2026-10-31, AI1 and HR1).

With the companion on, the Chat tab at rest ran about 65 to 130 animations:
at 4x CPU 5 long tasks and 540 ms blocked per 5 s, and the same animations
kept running while the companion was faded out on every other tab. Three
rules, each a fixed clock and fakes:

- an away companion (`nmb-away`) is not "may move" (`atlasMotionOK`), so
  every loop that asks rests;
- a slow frame budget (`atlasFrameBudget`) sets `data-atlas-lite` once the
  frames it timed run long, and never when they run well;
- the arm probe's animation state comes from its events, not a
  `getAnimations()` scan per arm per frame.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped_whole

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
MOTION = unwrapped_whole(JS / "atlas-motion.js")
LIFE = unwrapped_whole(JS / "atlas-life.js")
LAZY = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(src: str, name: str) -> str:
    match = re.search(rf"^function {name}\(.*?^\}}", src, re.S | re.M)
    assert match, name
    return match.group(0)


def _node(script: str):
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@needs_node
def test_an_away_companion_may_not_move() -> None:
    out = _node(
        r"""
const root = { dataset: {}, attrs: new Set(), hasAttribute(k) { return this.attrs.has(k); } };
globalThis.document = { documentElement: root };
"""
        + _fn(MOTION, "atlasMotionOK")
        + r"""
const buddy = (away) => ({ classList: { contains: (c) => c === "nmb-away" && away } });
const box = (b) => ({ dataset: {}, closest: () => b });
process.stdout.write(JSON.stringify({ here: atlasMotionOK(box(buddy(false))), away: atlasMotionOK(box(buddy(true))), figure: atlasMotionOK(box(null)) }));
"""
    )
    assert out == {"here": True, "away": False, "figure": True}


def _budget(frame_ms: float, hidden: bool = False, moving: bool = True, idle: bool = False, looks: int = 1, holds: bool = False) -> dict:
    """`idle`: the corner figure is there, nobody is at it and its loops are not held (L-ui-modernisation-318)."""
    return _node(
        r"""
const attrs = new Set();
const root = { setAttribute(k) { attrs.add(k); }, hasAttribute(k) { return attrs.has(k); } };
let t = 1000;
let queue = [];
globalThis.atlasTailCalm = { rest: { on: false, shed: false, holds: () => %s, quiet: () => true, stir() { this.stirred = true; } } };
globalThis.document = { documentElement: root, hidden: %s, querySelector: (sel) => (sel.includes("dragging") ? null : %s ? {} : null), getElementById: () => (%s ? { className: "nmb-walking" } : %s ? { className: "" } : null) };
globalThis.setTimeout = (fn) => fn();
globalThis.requestAnimationFrame = (fn) => queue.push(fn);
globalThis.performance = { now: () => t };
"""
        % (json.dumps(holds), json.dumps(hidden), json.dumps(moving or idle), json.dumps(moving), json.dumps(moving or idle))
        + re.search(r"^const atlasBudget = .*;$", LIFE, re.M).group(0)
        + re.search(r"^const ATLAS_MOVING = .*?;(?=\s*//|$)", LIFE, re.M).group(0)
        + _fn(LIFE, "atlasIdleTimed")
        + _fn(LIFE, "atlasFrameBudget")
        + r"""
const run = () => { atlasFrameBudget(t); for (let i = 0; i < 400 && queue.length; i += 1) { t += %s; queue.shift()(t); } };
run();
for (let n = 1; n < %d; n += 1) { t += 9000; run(); }
process.stdout.write(JSON.stringify({ lite: attrs.has("data-atlas-lite"), at: atlasBudget.at, shed: atlasTailCalm.rest.shed }));
"""
        % (frame_ms, looks)
    )


@needs_node
def test_slow_frames_set_the_lite_flag_and_good_ones_do_not() -> None:
    assert _budget(16.7)["lite"] is False
    assert _budget(28)["lite"] is True
    assert _budget(40)["lite"] is True


@needs_node
def test_a_figure_at_rest_is_not_timed_and_looks_again_at_once() -> None:
    # L-world-class-771: a rest sample read 60 fps and held the next look back a minute, so a walk that began after it ran
    # unmeasured (49.7 fps at 4x, lite not engaged). Slow frames at rest prove nothing about the walk; no verdict, no wait.
    out = _budget(40, moving=False)
    assert out["lite"] is False
    assert out["at"] == 0


@needs_node
def test_an_idle_figure_that_is_not_resting_is_timed_and_sheds_when_lite_is_not_enough() -> None:
    # L-ui-modernisation-318: the owner's log, 905 to 959 ms of every second with no input, the figure on "mains" or "always".
    # A first slow look engages the lite set and looks again in eight seconds; still slow, the rest holds (`rest.shed`).
    first = _budget(40, moving=False, idle=True)
    assert first["lite"] is True and first["shed"] is False
    assert first["at"] < -40000  # the next look is due in about eight seconds, not a minute
    both = _budget(40, moving=False, idle=True, looks=2)
    assert both["lite"] is True and both["shed"] is True
    good = _budget(16.7, moving=False, idle=True, looks=2)
    assert good["lite"] is False and good["shed"] is False


def test_a_figure_whose_mode_will_hold_its_loops_is_never_timed_idle() -> None:
    # companionperf, CI f840c21a3: atlas idle +0.290 ms a frame against 0.2. Under "still" the first two quiet seconds are not
    # at rest yet, and timing them ran a frame loop (`step`, atlas-life.js) inside the sweep's idle window.
    out = _budget(40, moving=False, idle=True, holds=True)
    assert out["lite"] is False and out["at"] == 0


def test_the_shed_holds_like_still_and_a_walk_never_sheds() -> None:
    holds = LIFE[LIFE.index("atlasTailCalm.rest.holds = () => {") :][:1700]
    # The power gate sits between the two since animations can be refused outright; still and shed both still hold.
    assert re.search(r'r\.mode === "still" \|\| [^;]*?!!r\.shed \|\|', holds)
    # Only an idle look sheds: a walk's slow frames engage lite and no more.
    assert "else if (idle) {" in _fn(LIFE, "atlasFrameBudget")


@needs_node
def test_a_hidden_tab_is_not_timed() -> None:
    assert _budget(60, hidden=True)["lite"] is False


def test_the_lite_and_away_sets_pause_by_one_rule() -> None:
    lite = r":root\[data-atlas-lite\] \.atl-figure-box \.[a-z-]+"
    drag = r"#nm-buddy\.nm-buddy-dragging \.[a-z-]+"
    # One selector per part since L-ui-modernisation-466 (each is filed under its class).
    rule = re.search(rf"((?:{lite},\s*)+#nm-buddy\.nmb-away :is\([^)]*\),\s*(?:{drag},\s*)*{drag}) \{{ animation-play-state: paused !important; \}}", LAZY)
    assert rule, "lite, away and dragging share one `!important` (the ratchet)"
    for kept in ("atl-idle-sway", "atl-lw-body", "atl-lw-breathe"):
        assert kept not in rule.group(1).split("#nm-buddy.nmb-away")[0], f"{kept} keeps running in the lite set"
    assert ":root[data-atlas-lite] .atl-orbiter .atl-orbiter-glow,\n:root[data-atlas-lite] .atl-orbiter .atl-orbiter-swirl { display: none; }" in LAZY


def test_the_ring_loops_rest_in_the_lite_set() -> None:
    frame = _fn(LIFE, "atlasTailFrame")
    assert 'hasAttribute("data-atlas-lite")' in frame
    assert "atlasFrameBudget(now)" in frame


def test_the_arm_probe_is_read_from_events_not_scanned_each_frame() -> None:
    frame = _fn(MOTION, "atlasRigFrame")
    assert "getAnimations" not in frame
    # (Read in the look since INBOX 1766, not in the frame.)
    look = re.search(r"^atlasRigWake\.look = function atlasRigLook\(.*?^\};", MOTION, re.S | re.M).group(0)
    assert "arm.running.size > 0" in look
    watch = _fn(MOTION, "atlasProbeWatch")
    for event in ("animationstart", "animationend", "animationcancel"):
        assert event in watch


@needs_node
def test_a_look_ends_when_the_walk_does() -> None:
    # companionperf, CI 0f37f1b69: atlas idle +0.265 ms a frame against 0.2. The entrance's act ended mid-look and the
    # three-second frame loop ran on into the idle window; the loop must stop with the movement it times.
    out = _node(
        r"""
const attrs = new Set();
const root = { setAttribute(k) { attrs.add(k); }, hasAttribute(k) { return attrs.has(k); } };
let t = 1000, moving = true, frames = 0;
const queue = [];
globalThis.atlasTailCalm = { rest: { on: false, shed: false, holds: () => true, quiet: () => true, stir() {} } };
globalThis.document = { documentElement: root, hidden: false, querySelector: (sel) => (sel.includes("dragging") ? null : moving ? {} : null), getElementById: () => (moving ? { className: "nmb-walking" } : null) };
globalThis.setTimeout = (fn) => fn();
globalThis.requestAnimationFrame = (fn) => queue.push(fn);
globalThis.performance = { now: () => t };
"""
        + re.search(r"^const atlasBudget = .*;$", LIFE, re.M).group(0)
        + re.search(r"^const ATLAS_MOVING = .*?;(?=\s*//|$)", LIFE, re.M).group(0)
        + _fn(LIFE, "atlasIdleTimed")
        + _fn(LIFE, "atlasFrameBudget")
        + r"""
atlasFrameBudget(t);
while (queue.length && frames < 400) { t += 16.7; frames += 1; if (frames === 10) moving = false; queue.shift()(t); }
process.stdout.write(JSON.stringify({ frames, lite: attrs.has("data-atlas-lite") }));
"""
    )
    assert out["frames"] <= 11, out  # a 3 s look at 60 fps is about 180 frames
    assert out["lite"] is False
