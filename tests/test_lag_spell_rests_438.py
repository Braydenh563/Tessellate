"""Source text: the rest's functions are read out of atlas-life.js and atlas-flat.js and run in node with fakes, because
the files need the companion's page to load whole; the spell keyframe names are a lint over the CSS.

A presence spell rests as idle does (L-general-438, the owner's lag log of 2026-12-12).

The stars act pegged the dashboard's main thread at 1000 ms a second for its 150 to 420 s: any act ended the
companion's rest, so the figure's 103 endless loops ran under the act (101 to 133 animations on `#nm-buddy`,
pf.js 14.6 to 20.8 ms of main-thread CPU a frame against 1.6 to 2.2 resting). A spell (`NMB_SPELLS`) is a long
quiet pose: the rest now holds the figure's loops under it and leaves the spell's own `atl-ds-*` keyframes playing.
A short busy act still wakes the figure. Runs the functions in node with fakes; fixed clock.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped_whole

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
LIFE = unwrapped_whole(JS / "atlas-life.js")
FLAT = (JS / "atlas-flat.js").read_text(encoding="utf-8")
ACTS = (JS / "avatars-acts.js").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _block(src: str, start: str, end: str) -> str:
    i = src.index(start)
    return src[i : src.index(end, i)]


def _node(code: str) -> dict:
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout)


@needs_node
def test_a_spell_rests_and_a_busy_act_does_not() -> None:
    """Driven in node: `resting` with a spell's class, a busy act's, both, and a spell while walking."""
    code = (
        "const atlasTailCalm = () => {};\n"
        'atlasTailCalm.states = new Set(["idle", "sit"]);\n'
        "let clock = 12500;\nconst performance = { now: () => clock };\n"
        "globalThis.AvatarKit = { NMB_SPELLS: { stars: {}, tea: {}, knit: {} } };\n"
        + _block(LIFE, "atlasTailCalm.rest = {", "//: Entering a rest pauses")
        + "atlasTailCalm.rest.holds = () => true;\natlasTailCalm.rest.at = 10000;\n"
        + r"""
const box = (cls) => ({ closest: () => ({ className: cls, hasAttribute: () => false }) });
const at = (cls) => atlasTailCalm.resting(box(cls), "idle");
process.stdout.write(JSON.stringify({
  stars: at("nmb-act-stars nmb-arms"),
  tea: at("nmb-act-tea"),
  juggle: at("nmb-act-juggle"),
  starsAndJuggle: at("nmb-act-stars nmb-act-juggle"),
  starsWalking: at("nmb-act-stars nmb-walking"),
}));
"""
    )
    assert _node(code) == {
        "stars": True,
        "tea": True,
        "juggle": False,
        "starsAndJuggle": False,
        "starsWalking": False,
    }


@needs_node
def test_the_rest_holds_the_figure_loops_under_a_spell_and_never_the_spell() -> None:
    """Driven in node: `rest.sync` over fake animations, through a spell's start, its end while resting, and the wake."""
    code = (
        "const atlasTailCalm = { rest: {} };\nlet resting = true;\n"
        "atlasTailCalm.resting = () => resting;\n"
        + _block(
            LIFE, "atlasTailCalm.rest.sync = (box, state) => {", "//: **The emblem holds its breath"
        )
        + r"""
const mk = (name) => ({ animationName: name, playState: "running",
  effect: { getComputedTiming: () => ({ iterations: Infinity }) },
  pause() { this.playState = "paused"; }, play() { this.playState = "running"; } });
const sway = mk("atl-lw-sway"), body = mk("atl-ds-stars-body"), tail = mk("atl-ds-stars-tail");
let anims = [sway, body, tail];
const host = { className: "nmb-act-stars nmb-arms", hasAttribute: () => false, getAnimations: () => anims };
const box = { closest: () => host };
atlasTailCalm.rest.sync(box, "idle");
const held = { sway: sway.playState, body: body.playState, tail: tail.playState };
// The spell ends while resting: its CSS gives the tail its own loop back, a new running animation.
const tailLoop = mk("atl-lw-tail");
anims = [sway, tailLoop];
host.className = "";
atlasTailCalm.rest.sync(box, "idle");
const ended = tailLoop.playState;
// A second, unchanged sync asks for no animations at all.
let asked = 0;
host.getAnimations = () => ((asked += 1), anims);
atlasTailCalm.rest.sync(box, "idle");
resting = false;
atlasTailCalm.rest.sync(box, "idle");
process.stdout.write(JSON.stringify({ held, ended, asked, woke: [sway.playState, tailLoop.playState] }));
"""
    )
    assert _node(code) == {
        "held": {"sway": "paused", "body": "running", "tail": "running"},
        "ended": "paused",
        "asked": 0,
        "woke": ["running", "running"],
    }


@needs_node
def test_the_flat_swap_does_not_poll_animations_through_a_spell() -> None:
    """Driven in node: `flat.soon` re-asks each second while the figure moves; under a spell that was a getAnimations
    style flush every second for minutes, so the act class is read and the animations are not asked for."""
    code = (
        "const atlasTailCalm = { rest: { on: true }, scroll: { on: false }, flat: {} };\n"
        "const later = []; const setTimeout = (fn) => (later.push(fn), 1);\n"
        "const document = { documentElement: { hasAttribute: () => false } };\n"
        "globalThis.requestIdleCallback = (fn) => (fn(), 1);\n"
        + _block(FLAT, "atlasTailCalm.flat.running = (buddy) =>", "\n  atlasTailCalm.flat.times")
        + "\n"
        + _block(FLAT, "atlasTailCalm.flat.soon = (buddy) => {", "\n  //: ")
        + r"""
let asked = 0, drawn = 0;
atlasTailCalm.flat.prepare = () => (drawn += 1);
const buddy = { id: "nm-buddy", className: "nmb-act-stars nmb-arms", hasAttribute: () => false, getAnimations: () => ((asked += 1), [{ playState: "running" }]) };
atlasTailCalm.flat.soon(buddy);
const spell = { asked, drawn, again: later.length };
buddy.className = ""; buddy.getAnimations = () => ((asked += 1), []);
later.shift()();
process.stdout.write(JSON.stringify({ spell, after: { asked, drawn } }));
"""
    )
    assert _node(code) == {
        "spell": {"asked": 0, "drawn": 0, "again": 1},
        "after": {"asked": 1, "drawn": 1},
    }


def test_every_spell_keyframe_is_named_for_the_rest_to_leave_playing() -> None:
    """The rest leaves `atl-ds-*` keyframes alone; a spell keyframe named otherwise would freeze the act."""
    import re

    css = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")
    spells = re.findall(r"^\s{4}(\w+): \{ spell:", ACTS, re.M)
    assert {"stars", "tea", "knit"} <= set(spells)
    for spell in spells:
        names = re.findall(
            rf"#nm-buddy\.nmb-act-{spell}\b[^{{]*\{{[^}}]*animation:\s*([\w-]+)", css
        )
        assert all(n.startswith("atl-ds-") or n == "none" for n in names), (spell, names)
