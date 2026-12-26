"""Source text: the loop hold is run in node, the confused mark is read from the files, so this file holds both kinds.

A mood that starts while the companion rests is held with the rest (L-world-class-1034).

atlasmoodfx.js measured 81 paints and 23 layouts a second while a mood with small effects lasted. The cause: the
rest holds every endless loop running when it begins; a mood the companion takes afterwards draws new ones (the
delighted sparkles' twinkle, six loops inside the layer svgs), which nothing held, and the pacer's rest beat reads
none, so they ran free at the frame rate. `atlasRestHold` (atlas-toss.js) now pauses a loop the moment it starts (`animationstart`) while the rest holds.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import unwrapped_whole

ROOT = Path(__file__).resolve().parents[1]
LIFE = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-life.js")
TOSS = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-toss.js")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _block(text: str, start: str, end: str) -> str:
    a = text.index(start)
    return text[a : text.index(end, a)]


@needs_node
def test_a_loop_that_starts_while_resting_is_held_and_plays_on_wake() -> None:
    """Runs `atlasRestHold` and `rest.sync` in node: the `animationstart` of a mood's loop pauses it into the held list."""
    code = (
        "const atlasTailCalm = { rest: {} };\nlet resting = true;\natlasTailCalm.resting = () => resting;\n"
        + _block(LIFE, "atlasTailCalm.rest.sync = (box, state) => {", "//: **The emblem holds its breath")
        + "\nconst document = { addEventListener() {} };\nglobalThis.atlasTailCalm = atlasTailCalm;\n"
        + _block(TOSS, "function atlasRestHold(event) {", "if (typeof document.addEventListener")
        + """
const mk = (name, iterations = Infinity) => ({ playState: "running", animationName: name, effect: { getComputedTiming: () => ({ iterations }) },
  pause() { this.playState = "paused"; }, play() { this.playState = "running"; } });
const old = mk("atl-lw-sway");
let anims = [old];
const host = { className: "", hasAttribute: () => false, getAnimations: () => anims };
const box = { closest: () => host };
const inBuddy = { closest: () => host, getAnimations: () => anims.filter((a) => a !== old) };
const start = (el, animationName) => atlasRestHold({ target: el, animationName });
const spark = mk("atl-twinkle"), once = mk("atl-fade", 1), spell = mk("atl-ds-stars-body");
anims = [old, spark, once, spell];
start(inBuddy, "atl-twinkle");
const before = [spark.playState];
anims = [old];
atlasTailCalm.rest.sync(box, "idle");
anims = [old, spark, once, spell];
start(inBuddy, "atl-twinkle");
const rest = anims.map((a) => a.playState);
for (const [el, name] of [[inBuddy, "atl-fade"], [inBuddy, "atl-ds-stars-body"], [{ closest: () => null, getAnimations: () => anims }, "atl-twinkle"]]) start(el, name);
const left = [once.playState, spell.playState];
const late = mk("atl-fall");
anims = [old, spark, late];
start(inBuddy, "atl-fall");
resting = false; atlasTailCalm.rest.sync(box, "idle");
process.stdout.write(JSON.stringify({ before, rest, left, woke: anims.map((a) => a.playState) }));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    # Before the rest holds anything (`held` is null) a start is left alone; once it holds, the endless loop is paused,
    # a finite one, a spell's own keyframes and one outside the companion are not.
    assert json.loads(run.stdout) == {
        "before": ["running"],
        "rest": ["paused", "paused", "running", "running"],
        "left": ["running", "running"],
        "woke": ["running", "running", "running"],
    }


def test_the_confused_mark_wobbles_on_a_layer_root_not_inside_a_drawing() -> None:
    """The `?` wobbled inside the head layer (`atl-wobble` on an svg group): the pacer stepped it at 10Hz, 4 layouts and 8
    paints a second for as long as the mood lasted (atlasmoodfx.js). The hearts and the Zs already rise on the `fx-1` root,
    which is a `transform` loop the compositor runs; the mark goes there too and the root wobbles about the mark.
    """
    import re

    atlas = (ROOT / "frontend" / "js" / "atlas.js").read_text(encoding="utf-8")
    move = _block(atlas, "function atlasMoveFx(layers)", "//: The lower body's box into")
    assert '.atl-fx-q' in move, "atlasMoveFx must carry the question mark to the fx-1 root"
    css = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
    assert re.search(r'\[data-atlas-mood="confused"\]\.atl-layer-fx-1 \{ animation: atl-wobble', css)
    assert re.search(r'\.atl-layer-fx-1\[data-atlas-mood="confused"\] \{ transform-origin: 10px 10px', css)
    layered = _block(css, "&.atl-layer :is(.atl-rig,", "{ animation: none; }")
    assert ".atl-fx-q" in layered, "inside a layer svg the group itself no longer animates"
