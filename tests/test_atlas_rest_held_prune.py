"""L-world-class-1561: the rest's held-animation list drops animations that ended, so a long mood-changing session
does not grow it by about seven loops per mood change.

Runs `atlasRestHold` in node against stand-in animations."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SCRIPT = """
const mk = (name, state) => ({ animationName: name, playState: state, effect: { getComputedTiming: () => ({ iterations: Infinity }) }, pause() { this.playState = "paused"; } });
const dead = [mk("a", "idle"), mk("b", "idle"), mk("c", "finished")];
const live = mk("d", "paused");
const fresh = mk("e", "running");
globalThis.atlasTailCalm = { rest: { held: [...dead, live] } };
const event = { animationName: "e", target: { closest: () => true, getAnimations: () => [fresh] } };
%(fn)s
atlasRestHold(event);
console.log(JSON.stringify(globalThis.atlasTailCalm.rest.held.map((a) => a.animationName)));
"""


def test_rest_hold_prunes_ended_animations():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    fn = re.search(r"function atlasRestHold\(event\) \{.*?\n\}\n", frontend_text("atlas-toss.js"), re.S).group(0)
    out = subprocess.run([node, "-e", SCRIPT % {"fn": fn}], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == ["d", "e"]
