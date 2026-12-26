"""Source text: which rules are light is read from the style sheet; the cost itself needs a browser (the sweep below).

L-general-3500: Atlas on "Always alive" cost the main thread 100 to 225 ms of every second with nobody at the app
(1x CPU; 433 to 676 at 4x). Decided: full motion while the app is in use, and after thirty seconds without a press a lighter
motion that ends at the next one. Measured in the app (the sweep is in git history, companionalive.js): 17 ms a second light, 27 still."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped_whole

ROOT = Path(__file__).resolve().parents[1]
LIFE = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-life.js")
CSS = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")


def _drive(body):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    start = LIFE.index("atlasTailCalm.rest = {")
    end = LIFE.index("//: **Held while the page scrolls**", start)
    code = (
        r"""
const atlasTailCalm = () => {};
atlasTailCalm.states = new Set(["idle"]);
let clock = 1000, mode = "always";
const performance = { now: () => clock }, prefs = { get: () => mode };
const on = {}, idle = [];
const document = { addEventListener: (type, fn) => (on[type] = fn), querySelector: () => null, body: { classList: { contains: () => false }, dataset: {} }, documentElement: { hasAttribute: () => false, setAttribute() {}, removeAttribute() {} } };
globalThis.document = document;
globalThis.requestIdleCallback = (fn) => idle.push(fn);
const loop = { playState: "running", animationName: "atl-sway", effect: { getComputedTiming: () => ({ iterations: Infinity }) }, pause() { this.playState = "paused"; }, play() { this.playState = "running"; } };
const attrs = {};
const host = { id: "nm-buddy", className: "", hasAttribute: () => false, getAnimations: () => [loop], toggleAttribute: (k, v) => (attrs[k] = v) };
const box = { closest: () => host };
"""
        + LIFE[start:end]
        + LIFE[LIFE.index("atlasTailCalm.rest.stir =") :].split("\n", 1)[0]
        + "\natlasTailCalm.rest.wake.add(() => atlasTailCalm.rest.sync(box, 'idle'));\n"
        "const beat = (at) => { clock = at; atlasTailCalm.rest.sync(box, 'idle'); return [loop.playState, !!attrs['data-atlas-light']]; };\n"
        "const press = (type, more) => { on[type]({ type, key: 'a', target: {}, pointerType: 'mouse', clientX: 0, clientY: 0, ...more }); while (idle.length) idle.shift()(); return [loop.playState, !!attrs['data-atlas-light']]; };\n"
        + body
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


def test_it_goes_light_after_thirty_seconds_and_a_key_anywhere_brings_it_back():
    got = _drive("process.stdout.write(JSON.stringify([beat(5000), beat(30500), beat(31100), press('keydown'), beat(40000), beat(62000)]));")
    assert got == [
        ["running", False],
        ["running", False],
        ["paused", True],
        ["running", False],
        ["running", False],
        ["paused", True],
    ]


def test_typing_far_from_it_is_using_the_app():
    got = _drive("const seen = []; for (let t = 5000; t < 90000; t += 5000) { clock = t; press('keydown'); seen.push(beat(t + 2500)[1]); } process.stdout.write(JSON.stringify(seen));")
    assert not any(got)


def test_a_still_figure_stays_still():
    assert _drive('mode = "still"; process.stdout.write(JSON.stringify([beat(5000), beat(60000)]));') == [["paused", False], ["paused", False]]


def test_the_light_motion_is_one_loop_on_one_layer():
    """Transforms only, on the one HTML box, so no part of the drawing restyles; off with the motion settings; never held by the rest."""
    frames = re.search(r"@keyframes atl-ds-light \{(.*?)\n\}", CSS, re.S)[1]
    assert set(re.findall(r"([a-z-]+):", frames)) == {"scale", "rotate"}
    rule = re.search(r"\n([^\n]*)\{ animation: atl-ds-light [^}]*infinite; \}", CSS)[1]
    assert rule.rstrip().endswith("[data-atlas-light] .atl-figure-box")
    assert '[data-avatar-motion="off"]' in rule and '[data-motion="reduced"]' in rule
