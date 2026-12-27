"""Source text: the frames are drawn inside the app window's own browser, so the functions are read from the file and run in node.

Owner 2026-12-05: "drew 48 frames ... in 70.2 s" for the desktop companion's own frames.

Two costs in `frontend/js/desk-frames.js`, measured in Chromium on a name-mark figure (59 elements, 54 frames):
every computed value of every element was baked inline, 968 KB of markup a frame to serialise and parse back as an
SVG picture (173 KB now, the frames pixel-identical, the whole draw 8.7 s to 4.5 s); and a frame was begun only by
the poll after the last one was taken, so each frame cost the host two round trips or more of its `evaluate_js`
(at 250 ms a round trip, see the CHANGELOG line). The functions run in node with stand-ins for the DOM.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(source: str, name: str) -> str:
    match = re.search(rf"^(async )?function {name}\(.*?^\}}", source, re.S | re.M)
    assert match, f"{name} is gone from desk-frames.js"
    return match.group(0)


def _node(script: str) -> dict:
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


SOURCE = (JS_DIR / "desk-frames.js").read_text(encoding="utf-8")


def _page(frames: int) -> str:
    """The queue's own functions with a picture that loads when the script says, and the next task run at once."""
    limits = [re.search(rf"^const {name} = .*$", SOURCE, re.M).group(0) for name in ("DESK_FRAMES_PER_POLL", "DESK_FRAMES_IN_FLIGHT")]
    return (
        "const DESK_FRAME_BOX = {width: 1, height: 1}; const DESK_FRAME_SCALE = 2; const deskFrames = {job: null};\n"
        + "\n".join(limits) + "\n"
        "function deskFramesPose() {} function deskFramesEnd(job) { job.done = true; } const deskFramesLater = (run) => run();\n"
        "let pending = []; function deskFramesShot() { return {then(ok) { pending.push(() => ok('png')); }}; }\n"
        + "\n".join(_fn(SOURCE, name) for name in ("deskFramesFill", "deskFramesDraw", "deskFramesNext")) + "\n"
        f"deskFrames.job = {{queue: Array.from({{length: {frames}}}, (_, i) => ({{name: 'f' + i}})), done: false, results: [],"
        " error: '', drawing: 0, filling: false};\n"
    )


def test_the_page_draws_on_and_a_poll_takes_every_frame_ready() -> None:
    """The page draws without waiting for a poll and a poll takes up to eight ready frames: 12 frames in 4 polls (a
    wait, 8, 4, the done), where a frame begun only by a poll took two polls (a wait, then the frame)."""
    script = (
        _page(12) +
        "let polls = 0, frames = 0;\n"
        "for (;;) {\n"
        "  const answer = deskFramesNext(); polls += 1;\n"
        "  while (pending.length) pending.shift()();  /* a host round trip outlasts the draws */\n"
        "  if (answer === 'wait') continue;\n"
        "  const data = JSON.parse(answer); if (data.done) break; frames += Array.isArray(data) ? data.length : 1;\n"
        "}\n"
        "process.stdout.write(JSON.stringify({polls, frames}));"
    )
    assert _node(script) == {"polls": 4, "frames": 12}  # measured before the fix: 25 polls


def test_a_frame_does_not_wait_for_the_one_before_to_load() -> None:
    """A picture's load is what waits in a minimised window (Windows runner: 48 frames in 30 to 35 s, one after
    another): eight are under way before any has loaded."""
    script = _page(12) + "deskFramesNext();\nprocess.stdout.write(JSON.stringify({under_way: pending.length, left: deskFrames.job.queue.length}));"
    assert _node(script) == {"under_way": 8, "left": 4}


def test_overlapping_waits_are_counted_once() -> None:
    """Eight pictures waiting at once are one wait on the clock, not eight."""
    script = (
        _fn(SOURCE, "deskFramesWaited")
        + "\nconst job = {}; process.stdout.write(JSON.stringify([[0, 100], [1, 101], [2, 50], [200, 230]]"
        + ".map(([a, c]) => deskFramesWaited(job, a, c))));"
    )
    assert _node(script) == [100, 1, 0, 30]


def test_custom_animation_and_transition_names_are_not_read_for_a_still_picture() -> None:
    """Windows, 2026-12-27: 48 frames in 27 s (limit 15), most of it reading 672 names an element a frame."""
    script = (
        "const deskFrames = {}; const document = {documentElement: {}};\n"
        "function getComputedStyle() { return ['--accent', 'animation-name', 'transition-delay', 'transform', 'fill']; }\n"
        + _fn(SOURCE, "deskFramesProps") + "\n"
        "process.stdout.write(JSON.stringify({names: deskFramesProps()}));"
    )
    assert _node(script) == {"names": ["transform", "fill"]}


def test_a_baked_copy_leaves_out_what_it_would_compute_anyway() -> None:
    """A value is written only when it differs from the bare default or from the parent's; the root keeps all."""
    script = (
        "const deskFrames = {};\n"
        "function el(name, values, kids = []) { return {nodeType: 1, namespaceURI: 'http://www.w3.org/2000/svg', localName: name,\n"
        "  values, childNodes: kids, cloneNode() { const c = {written: {}, kids: [], style: {setProperty(k, v) { c.written[k] = v; }},\n"
        "  removeAttribute() {}, appendChild(k) { c.kids.push(k); return k; }}; return c; }}; }\n"
        "function getComputedStyle(e) { const v = e.values; return Object.assign(Object.keys(v), {getPropertyValue: (k) => v[k]}); }\n"
        "function deskFramesProps() { return ['fill', 'opacity', 'box-sizing']; }\n"
        "function deskFramesBare() { return ['black', '1', 'content-box']; }\n"
        + _fn(SOURCE, "deskFramesBake") + "\n"
        "const child = el('path', {fill: 'black', opacity: '0.5', 'box-sizing': 'content-box'});\n"
        "const root = el('g', {fill: 'red', opacity: '1', 'box-sizing': 'content-box'}, [child]);\n"
        "const out = deskFramesBake(root, false, null, {});\n"
        "process.stdout.write(JSON.stringify({root: Object.keys(out.written).sort(), child: Object.keys(out.kids[0].written).sort()}));"
    )
    got = _node(script)
    assert got["root"] == ["box-sizing", "fill", "opacity"]
    # fill: the default, but the parent's is red, so it is written (it would inherit red); opacity: not the default
    assert got["child"] == ["fill", "opacity"]


def test_the_host_takes_a_list_of_frames_in_one_answer() -> None:
    """`capture.fetch_frames` reads a poll's list: 48 frames in 6 answers of 8 and the done."""
    from tessellate.core.overlay import capture
    from tests.test_desk_own_companion_1684 import Clock, figure_png

    names, polls = list(capture.CAPTURED), []

    def page(script: str):
        if script == capture.LOAD_SCRIPT:
            return "ready"
        if script == capture.START_SCRIPT:
            return str(len(names))
        polls.append(script)
        batch, names[:8] = names[:8], []
        return json.dumps([{"name": n, "png": figure_png(n)} for n in batch]) if batch else json.dumps({"done": True})

    clock = Clock()
    frames = capture.fetch_frames(page, sleep=clock.sleep, clock=clock)
    assert len(frames) == 48 and len(polls) == 7


def test_a_frame_is_valid_xml_with_one_namespace() -> None:
    """The owner, 2026-12-25: a companion of one's own, a saved one and a persona's all fell back to Atlas: the serialiser
    writes the namespace itself, a second made every frame invalid, and no picture of it ever loaded."""
    script = (
        "const DESK_FRAME_BOX = {width: 1, height: 1}; const DESK_FRAME_SCALE = 2; let svg = '';\n"
        "const el = () => ({style: {setProperty() {}}, appendChild() {}, getContext: () => ({scale() {}, drawImage() {}}), toDataURL: () => 'data:image/png;base64,AA'});\n"
        "const deskFramesBake = el; const document = {createElementNS: el, createElement: el};\n"
        "class XMLSerializer { serializeToString() { return '<div xmlns=\"http://www.w3.org/1999/xhtml\"></div>'; } }\n"
        "class Image { set src(v) { svg = decodeURIComponent(v); setTimeout(() => this.onload()); } }\n"
        + _fn(SOURCE, "deskFramesWaited") + "\n"
        + _fn(SOURCE, "deskFramesShot")
        + "\ndeskFramesShot({}).catch(() => {}).then(() => console.log(JSON.stringify({times: svg.split('http://www.w3.org/1999/xhtml').length - 1})));"
    )
    assert _node(script) == {"times": 1}


def test_a_raised_arm_keeps_its_shoulder_between_frames() -> None:
    """Only what a frame set (always important) is taken off before the next: the arm's own origin went with it, and the
    waving arm hung beside the body."""
    script = (
        "const style = {held: {'transform-origin': '', transform: 'important'}, gone: [], getPropertyPriority(n) { return this.held[n]; }, removeProperty(n) { this.gone.push(n); }};\n"
        "const clone = {dataset: {}, querySelector: () => null, querySelectorAll: () => [{style}], getAnimations: () => []};\n"
        + _fn(SOURCE, "deskFramesPose")
        + "\ntry { deskFramesPose(clone, {classes: [], pose: 'wave'}); } catch {} console.log(JSON.stringify(style.gone));"
    )
    assert _node(script) == ["transform"]
