"""The companion at rest (W14, owner decision Q10; audit-1108-perf P1 and P5).

Measured with the companion on, the page at rest restyled and laid out 30 to
45 times a second (the dress morph at 10 Hz, the pacer at 20 Hz, the tail's
settle, a glance or a mood every few seconds). Two seconds from the last
input, not walking and doing nothing, the drawn loops stop; the first input
starts them again in the next frame. A key typed in a field is not input, so
typing with it at rest costs what typing with it off costs. Fixed clock, fakes.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text, with_pieces
from tests._js_scope import raw_whole, unwrapped, unwrapped_whole

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
LIFE = unwrapped_whole(JS / "atlas-life.js")
AVATARS = frontend_text("avatars.js")
MICRO = unwrapped((JS / "atlas-micro.js").read_text(encoding="utf-8"))
ATLAS = (JS / "atlas.js").read_text(encoding="utf-8")
MOTION = raw_whole(JS / "atlas-motion.js")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _block(src: str, start: str, end: str) -> str:
    i = src.index(start)
    return src[i : src.index(end, i)]


@needs_node
def test_resting_needs_two_quiet_seconds_a_calm_state_and_no_act() -> None:
    code = (
        "const atlasTailCalm = () => {};\n"
        'atlasTailCalm.states = new Set(["idle", "sit"]);\n'
        "let clock = 10000;\nconst performance = { now: () => clock };\n"
        + _block(LIFE, "atlasTailCalm.rest = {", "//: Entering a rest pauses")
        + "atlasTailCalm.rest.holds = () => true;\n"
        + r"""
const buddy = (cls) => ({ className: cls, hasAttribute: (a) => a === "data-board-moving" && /\bboard\b/.test(cls) });
const box = (cls) => ({ closest: () => (cls === null ? null : buddy(cls)) });
const at = (ms, cls, state) => { clock = 10000 + ms; return atlasTailCalm.resting(box(cls), state); };
atlasTailCalm.rest.at = 10000;
process.stdout.write(JSON.stringify({
  fresh: at(500, "", "idle"),
  quiet: at(2500, "", "idle"),
  walking: at(2500, "nmb-walking", "idle"),
  act: at(2500, "nmb-act-juggle", "idle"),
  carried: at(2500, "nmb-poofing", "idle"),
  thinking: at(2500, "nmb-think", "idle"),
  busyState: at(2500, "", "glide"),
  large: at(2500, null, "idle"),
  boardMoves: at(500, "board", "idle"),
  boardMovesWalking: at(500, "board nmb-walking", "idle"),
  boardMovesBusy: [at(500, "board nmb-fitting", "idle"), at(500, "board nmb-think", "idle"), at(500, "board nmb-act-juggle", "idle"), at(500, "board", "glide")],
}));
atlasTailCalm.rest.holds = () => false;
process.stdout.write("\n" + JSON.stringify(at(500, "board", "idle")));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    first, setting_off = run.stdout.split("\n")
    got = json.loads(first)
    assert got == {"fresh": False, "quiet": True, "walking": False, "act": False, "carried": True, "thinking": False, "busyState": False, "large": False, "boardMoves": True, "boardMovesWalking": False, "boardMovesBusy": [True, True, True, True]}
    #: Carried from page to page (wind, a cloud, a bubble) five seconds after a press, it is moved, not acting: a travel
    #: woke 112 of its loops for 0.4 s on each page change.
    #: Under a board gesture it holds still in any state but a walk, and whatever the motion setting: as the CSS hold on a
    #: name mark does. Mid-fit (`nmb-fitting`) its 106 loops ran through a pan, 206ms of native work in the first 250ms.
    assert json.loads(setting_off) is True
    # A board pan or zoom under it is not its input (mapperf, Atlas on a 500-topic map: the pan's pointer moves woke the
    # rest and played its loops by script, past the CSS hold, worst pan step 114 to 151ms against a 50ms bar).


def test_the_drawn_loops_ask_whether_it_rests() -> None:
    # The morph timer, the pacer, the saccade, the glance clock, the mood drift and the tail's act pick.
    assert "atlasTailCalm.rest.sync(box, low.state)" in LIFE
    assert "atlasTailCalm?.rest.on" in AVATARS and "nameMarkBuddyTempo" in AVATARS
    assert "atlasTailCalm?.rest.on" in MOTION
    assert "atlasTailCalm?.rest.on" in MICRO
    assert "atlasTailCalm?.rest.on" in ATLAS
    assert "atlasTailCalm.resting(box, tail.state)" in LIFE


def test_input_wakes_in_the_next_frame_and_typing_in_a_field_is_not_input() -> None:
    wake = _block(LIFE, 'for (const type of typeof document.addEventListener', "//: On the function, not the shared scope")
    # Intent unchanged, text moved (L184): the delayed wake calls the shared `stir` (input or the desk window leaving its rest).
    # Intent moved (base merge, L-ui-modernisation-251): a pointer move waits for a wheel (`ATLAS_REST_MOVE_MS`), which
    # covers a hover then a wheel on a board; a gesture's end wakes on `rest.soon`; any other input wakes next task.
    # Intent unchanged, text moved (L-ui-modernisation-367): the wake goes through `rest.idle`, after the click's frame.
    assert "atlasTailCalm.rest.idle()" in wake, "the wake is not the input handler's cost"
    assert 'if (type === "wheel") r.stirLater = true;' in wake and "ATLAS_REST_MOVE_MS" in wake
    # Intent widened (the owner's lag log, 2026-12-22): no key wakes it but its own and a field's Enter (run in test_companion_key_rest_1222.py).
    assert 'if (type === "keydown" && !atlasTailCalm.rest.mine(event)) return;' in wake


def test_a_key_does_not_rewrite_the_drowsy_class() -> None:
    # `remove` writes the attribute even when the class is absent: one restyle of the companion per key.
    assert 'if (buddy.classList.contains("nmb-drowsy")) buddy.classList.remove("nmb-drowsy");' in AVATARS


def test_a_blink_does_not_wake_the_rig() -> None:
    # The strip grew `atl-easing` beside `atl-blinking` (the mood's ease moves no arm either); a blink is still ignored.
    assert re.search(r"replace\(/\\batl-\(\?:blinking\|easing\)\\b/g", MOTION)


@needs_node
def test_motion_at_rest_is_a_setting_still_when_idle_by_default() -> None:
    # Decision 55: "always" never rests, "mains" rests on battery only, "still" always rests. Intent moved
    # (the owner, 2026-11-29, L-ui-modernisation-217): the default is "still", since idle Atlas on mains cost
    # about 135 ms/s against the 120 cap; a machine with no battery reading is on mains for "mains".
    # Asked in use: thirty seconds after the last press all of them rest, lightly (L-general-3500, test_atlas_light_3500.py).
    # Also L-general-47, 2026-11-21: the default was "mains" and Atlas then cost +340 to +563 ms/s of main thread idle; resting, +24.
    code = (
        "const atlasTailCalm = () => {};\n"
        "let clock = 0, stored = null;\nconst performance = { now: () => clock };\n"
        "const prefs = { get: (k, f) => (stored === null ? f : stored) };\n"
        "let charging = true, api = true;\n"
        'Object.defineProperty(globalThis, "navigator", { configurable: true, get: () => (api ? '
        "{ getBattery: () => Promise.resolve({ get charging() { return charging; }, addEventListener() {} }) } : {}) });\n"
        + _block(LIFE, "atlasTailCalm.rest = {", "//: **Whether the rest may hold now**")
        + _block(LIFE, "//: **Whether the rest may hold now**", "//: At rest: a corner companion")
        + """
const at = async (mode, onBattery, hasApi = true) => {
  stored = mode; charging = !onBattery; api = hasApi; clock += 5000; atlasTailCalm.rest.asked = false; atlasTailCalm.rest.battery = false;
  atlasTailCalm.rest.holds();
  await Promise.resolve(); await Promise.resolve();
  clock += 5000; atlasTailCalm.rest.pressAt = clock; return atlasTailCalm.rest.holds();
};
(async () => {
  process.stdout.write(JSON.stringify({
    unset: await at(null, false), unsetBattery: await at(null, true),
    always: await at("always", true), still: await at("still", false),
    mainsPlugged: await at("mains", false), mainsBattery: await at("mains", true), mainsNoApi: await at("mains", true, false),
  }));
})();
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {
        "unset": True, "unsetBattery": True, "always": False, "still": True,
        "mainsPlugged": False, "mainsBattery": True, "mainsNoApi": False,
    }


@needs_node
def test_unplugging_stops_the_full_loops_at_once_and_plugging_in_starts_them() -> None:
    # The full mode is the opt-in: it is not held to the idle budget, but a `chargingchange` to battery rests it in that
    # event (the wakers run `sync`, which pauses the loops), not at the next morph tick or the next second's re-read.
    """Source text: the battery event and the animation loops exist only in a browser; this pins the handler that stops and starts them."""
    code = (
        "const atlasTailCalm = () => {};\n"
        "let clock = 0;\nconst performance = { now: () => clock };\n"
        'const prefs = { get: () => "mains" };\n'
        'const battery = { charging: true, on: null, addEventListener(type, fn) { if (type === "chargingchange") this.on = fn; } };\n'
        'Object.defineProperty(globalThis, "navigator", { configurable: true, value: { getBattery: () => Promise.resolve(battery) } });\n'
        + _block(LIFE, "atlasTailCalm.rest = {", "//: **Whether the rest may hold now**")
        + _block(LIFE, "//: **Whether the rest may hold now**", "//: At rest: a corner companion")
        + """
const seen = [];
atlasTailCalm.rest.wake.add(() => seen.push(atlasTailCalm.rest.holds()));
(async () => {
  const before = atlasTailCalm.rest.holds();
  await Promise.resolve(); await Promise.resolve();
  const plugged = atlasTailCalm.rest.holds();
  clock += 10;
  battery.charging = false; battery.on();
  const unplugged = atlasTailCalm.rest.holds();
  battery.charging = true; battery.on();
  process.stdout.write(JSON.stringify({ before, plugged, unplugged, again: atlasTailCalm.rest.holds(), seen }));
})();
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"before": False, "plugged": False, "unplugged": True, "again": False, "seen": [True, False]}


def test_the_setting_is_wired_and_reset_clears_it() -> None:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    controls = with_pieces("settings-controls.js")
    settings = (JS / "settings-appearance.js").read_text(encoding="utf-8")
    assert 'id="avatar-buddy-rest"' in html and html.count('<option value="mains">') == 1
    # The default is the first option, so a fresh select shows what `holds` does with no choice stored.
    assert re.search(r'<select id="avatar-buddy-rest"[^>]*>\s*<option value="still">', html)
    assert 'prefs.get("avatar-buddy-rest", null) || "still"' in settings
    assert 'prefs.set("avatar-buddy-rest", e.target.value)' in controls
    reset = settings[settings.index("const RESET_KEYS = {") : settings.index("Object.assign(window")]
    for key in ("avatar-buddy-motion", "avatar-buddy-rest", "avatar-buddy-entrances"):
        assert f'"{key}"' in reset, f"Reset appearance clears {key} (B60)"


def test_a_key_rewrites_no_class_on_the_chat_dock_or_its_clear_button() -> None:
    panes = (JS / "settings-panes.js").read_text(encoding="utf-8")
    clear = (JS / "field-clear.js").read_text(encoding="utf-8")
    assert 'if (dock?.classList.contains("ring-held")) dock.classList.remove("ring-held");' in panes
    assert 'if (button.classList.contains("hidden") === full) button.classList.toggle("hidden", !full);' in clear


def test_a_new_figure_looks_at_once_whether_it_covers_a_control() -> None:
    # L-general-47: switching the companion kept the old figure's spot, and Atlas's shape over it covered the status
    # bar's Navigation history until the next idle look 7.7 s on; its walk off was the idle window's +340 ms/s.
    """Source text: covering a control is a layout question for a running page; this pins the call made when a figure is built."""
    swap = _block(AVATARS, "if (buddy.dataset.seed !== seed) {", "//: **Never drawn before it has a place**")
    assert "if (!fresh) queueNameMarkBuddyCheck();" in swap


@needs_node
def test_a_board_gesture_also_holds_the_looks_already_easing() -> None:
    """Runs `rest.sync` itself in node; it reads the function out of atlas-life.js because the file needs a page to load whole."""
    # mapperf, 500 topics, Atlas on, every loop held: a zoom step still read 58 to 66ms against 15 to 34 off. The
    # gaze and lean transitions the pointer had started (the irises' translate, three layers' rotate) repainted the
    # figure every frame of the gesture. Under a board gesture they are held with the loops; at rest they are not.
    code = (
        "const atlasTailCalm = { rest: {} };\nlet board = false;\nlet resting = true;\n"
        "atlasTailCalm.resting = () => resting;\n"
        + _block(LIFE, "atlasTailCalm.rest.sync = (box, state) => {", "//: Typing in a field is not")
        + """
const mk = (kind) => ({ kind, playState: "running", transitionProperty: kind === "ease" ? "rotate" : undefined,
  effect: { getComputedTiming: () => ({ iterations: kind === "loop" ? Infinity : 1 }) },
  pause() { this.playState = "paused"; }, play() { this.playState = "running"; } });
const run = (onBoard) => {
  board = onBoard; resting = true; atlasTailCalm.rest.held = null;
  const anims = [mk("loop"), mk("ease"), mk("blink")];
  const host = { hasAttribute: (a) => a === "data-board-moving" && board, getAnimations: () => anims };
  const box = { closest: () => host };
  atlasTailCalm.rest.sync(box, "idle");
  const held = anims.map((a) => a.playState);
  resting = false; atlasTailCalm.rest.sync(box, "idle");
  return { held, after: anims.map((a) => a.playState) };
};
process.stdout.write(JSON.stringify({ board: run(true), rest: run(false) }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {
        "board": {"held": ["paused", "paused", "running"], "after": ["running", "running", "running"]},
        "rest": {"held": ["paused", "running", "running"], "after": ["running", "running", "running"]},
    }


@needs_node
def test_a_gesture_ending_at_rest_plays_the_held_eased_looks() -> None:
    """L-general-1780: the looks held under a gesture (a transition mid-crossfade) stayed paused after the gesture ended while
    the figure was still resting, until real input. `rest.sync` with the board clear plays them; the loops stay held."""
    code = (
        "const atlasTailCalm = { rest: {} };\nlet board = true;\n"
        "atlasTailCalm.resting = () => true;\n"
        + _block(LIFE, "atlasTailCalm.rest.sync = (box, state) => {", "//: Typing in a field is not")
        + """
const mk = (kind) => ({ kind, playState: "running", transitionProperty: kind === "ease" ? "rotate" : undefined,
  effect: { getComputedTiming: () => ({ iterations: kind === "loop" ? Infinity : 1 }) },
  pause() { this.playState = "paused"; }, play() { this.playState = "running"; } });
const anims = [mk("loop"), mk("ease")];
const host = { className: "", hasAttribute: (a) => a === "data-board-moving" && board, getAnimations: () => anims };
const box = { closest: () => host };
atlasTailCalm.rest.sync(box, "idle");
const held = anims.map((a) => a.playState);
board = false; atlasTailCalm.rest.sync(box, "idle");
process.stdout.write(JSON.stringify({ held, after: anims.map((a) => a.playState) }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"held": ["paused", "paused"], "after": ["paused", "running"]}


def test_a_wake_waits_a_moment_and_does_not_play_what_a_board_gesture_holds() -> None:
    """The pointer arriving just before a wheel woke the rest: about 103 loops played, then paused by the zoom's start,
    each a restyle of the figure in the zoom's first step (mapperf, 500 topics: 41 to 60ms with Atlas, 22 to 25
    without). `soon` waits `wakeMs` and skips the wake while the board moves (its start already ran `stir`).
    """
    soon = _block(LIFE, "atlasTailCalm.rest.soon = ", "\n//: ")
    assert "clearTimeout(r.soonTimer)" in soon and "atlasTailCalm.rest.wakeMs" in soon
    assert re.search(r'hasAttribute\?\.\("data-board-moving"\)\) atlasTailCalm\.rest\.stir\(\)', soon), soon
    assert 0 < int(re.search(r"wakeMs: (\d+)", LIFE).group(1)) <= 300, "a wake slower than 300ms reads as a lag"


def test_a_board_gesture_is_not_input_to_the_rest() -> None:
    """Counted as input, a pan's own pointer moves ended it awake: its end played the 103 held loops, and the zoom's
    first step paused them again (mapperf, 500 topics, Atlas: zoom step 0 at 39 to 145ms, 22 to 28 without).
    """
    wake = _block(LIFE, 'for (const type of typeof document.addEventListener', "//: On the function, not the shared scope")
    skip = wake.find('hasAttribute?.("data-board-moving")) return;')
    assert skip != -1, "input under a board gesture still counts as the companion's input"
    assert skip < wake.find("r.at = performance.now()"), "the skip must come before the rest's clock moves"
