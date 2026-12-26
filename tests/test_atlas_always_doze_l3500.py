"""Source text: the morph's step and the CSS need a browser; the rest block itself runs in node.

L-general-3500: "Always alive" falls to the lighter set after 30 s without input, and comes back on any input.

The rest block of atlas-life.js runs in a node vm with a fake clock; no browser.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import raw_whole

ROOT = Path(__file__).resolve().parents[1]
LIFE = raw_whole(ROOT / "frontend" / "js" / "atlas-life.js")
MORPH = raw_whole(ROOT / "frontend" / "js" / "atlas-morph.js")
CSS = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")
NODE = shutil.which("node")


def _run(body: str, mode: str = "always", battery: bool = False):
    block = re.search(r"^  atlasTailCalm\.rest = \{.*?(?=^  //: \*\*Held while the page scrolls)", LIFE, re.S | re.M)
    assert block
    script = f"""
let t = 0;
const on = {{}};
globalThis.performance = {{ now: () => t }};
globalThis.setTimeout = (fn) => 1;
globalThis.clearTimeout = () => {{}};
globalThis.document = {{ addEventListener: (k, fn) => (on[k] ||= []).push(fn), querySelector: () => null, body: {{ classList: {{ contains: () => false }} }} }};
globalThis.prefs = {{ get: () => {json.dumps(mode)} }};
globalThis.navigator = {{}};
const atlasTailCalm = {{ states: new Set(["idle"]), pass: () => {{}}, scroll: {{ on: false }} }};
{block.group(0)}
const rest = atlasTailCalm.rest;
rest.battery = {json.dumps(battery)};
const attrs = new Set();
const loop = {{ playState: "running", pause() {{ this.playState = "paused"; }}, play() {{ this.playState = "running"; }} }};
const host = {{ id: "nm-buddy", className: "", hasAttribute: (a) => attrs.has(a), getAnimations: () => [],
  setAttribute: (a) => attrs.add(a), removeAttribute: (a) => attrs.delete(a) }};
const box = {{ closest: () => host, atlasLoops: [loop] }};
const out = [];
const see = () => out.push([attrs.has("data-atlas-idle"), loop.playState]);
const at = (ms) => {{ t = ms; atlasTailCalm.rest.sync(box, "idle"); see(); }};
const input = (type, extra = {{}}) => {{ for (const fn of on[type]) fn({{ type, target: null, ...extra }}); see(); }};
{body}
console.log(JSON.stringify(out));
"""
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


pytestmark = pytest.mark.skipif(not NODE, reason="node is not installed")

FULL = [False, "running"]
LIGHT = [True, "paused"]


def test_thirty_seconds_without_input():
    assert _run("at(29000); at(31000);") == [FULL, LIGHT]


@pytest.mark.parametrize("kind", ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"])
def test_each_input_brings_full_motion_back_at_once(kind):
    # No step between: the input itself restores it, and the next steps keep it until 30 s pass again.
    out = _run(f"at(31000); t = 40000; input('{kind}', {{ key: 'a', pointerType: 'pen' }}); at(41000); at(71000);")
    assert out == [LIGHT, FULL, FULL, LIGHT]


def test_still_mode_never_dozes():
    assert [a for a, _ in _run("at(31000);", mode="still")] == [False]


def test_mains_mode_never_dozes():
    assert _run("at(31000);", mode="mains") == [FULL]


def test_a_walk_is_not_dozed():
    assert _run("host.className = 'nmb-walking'; at(31000);") == [FULL]


def test_the_morph_holds_its_shapes_while_dozing():
    assert re.search(r"box\.atlasDozing", MORPH)


def test_css_pauses_the_lite_loops_for_a_dozing_figure_only():
    for part in ("orbit-arm", "orbiter", "lw-neb", "lw-hair", "lw-lower", "lw-root", "ring-spin"):
        assert f"[data-atlas-idle] .atl-figure-box .atl-{part}" in CSS
    for kept in ("lw-breathe", "lid"):
        assert f"[data-atlas-idle] .atl-figure-box .atl-{kept}" not in CSS


def test_a_figure_replaced_while_dozing_does_not_break_input():
    """avatars-sync.js swaps the figure's box: the old one has no host left."""
    out = _run("at(31000); box.closest = () => null; input('keydown'); input('pointermove'); box.closest = () => host; at(62000);")
    assert out == [LIGHT, FULL, FULL, LIGHT]
