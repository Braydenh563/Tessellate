"""A far mouse leaves Atlas resting, and the figure's writers skip unchanged values (L-ui-modernisation-367).

Every pointer move or press anywhere on the page woke the resting figure and played its hundred loops, so each frame
of a press or a hover across the page restyled the whole figure (3 s of a far mouse at 4x: 1,480 to 2,183 ms of style
recalc awake, 292 to 354 resting; scratchpad/ui-sweeps/companionevents.js measures the events). The look's custom
properties and the tail's paths are written only when they change. pytest runs no browser: the far test runs the
function in node, the writers are read from the source.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
LIFE = (JS / "atlas-life.js").read_text(encoding="utf-8")
ACT = (JS / "avatars-act.js").read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _block(src: str, start: str, end: str = "\n  };") -> str:
    i = src.index(start)
    return src[i : src.index(end, i) + len(end)]


@needs_node
def test_a_mouse_beyond_its_reach_is_far_and_a_touch_or_a_near_mouse_is_not() -> None:
    code = (
        "const atlasTailCalm = { rest: {} };\n"
        "globalThis.AvatarKit = { nameMarkBuddyHeadAt: () => [1000, 600, 1] };\n"
        + _block(LIFE, "atlasTailCalm.rest.far = (event) => {")
        + r"""
const far = (x, y, pointerType = "mouse") => atlasTailCalm.rest.far({ clientX: x, clientY: y, pointerType });
const out = { across: far(200, 200), near: far(1100, 650), edge: far(1219, 600), touch: far(200, 200, "touch"), pen: far(200, 200, "pen") };
globalThis.AvatarKit = { nameMarkBuddyHeadAt: () => [1000, 600, 2] };
out.large = far(1300, 600);
globalThis.AvatarKit = undefined;
out.noKit = far(200, 200);
process.stdout.write(JSON.stringify(out));
"""
    )
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == {"across": True, "near": False, "edge": False, "touch": False, "pen": False, "large": False, "noKit": False}


def test_the_rest_listener_lets_a_far_move_or_press_pass_and_other_input_still_wakes() -> None:
    listener = LIFE[LIFE.index('for (const type of typeof document.addEventListener === "function" ? ["pointermove", "pointerdown"') :]
    listener = listener[: listener.index("const was = performance.now() - r.at > r.after;")]
    assert '(type === "pointermove" || type === "pointerdown") && atlasTailCalm.rest.far(event)) return;' in listener
    assert LIFE.index("atlasTailCalm.rest.far = (event) => {") < LIFE.index(listener[:60])
    far = _block(LIFE, "atlasTailCalm.rest.far = (event) => {")
    assert "getBoundingClientRect" not in far, "no layout is read in the input"


def test_the_look_and_the_tail_write_only_what_changed() -> None:
    setter = _block(ACT, "nameMarkBuddyAim.set = (buddy, name, value) => {")
    assert "el.style.getPropertyValue(name) !== value" in setter
    draw = _block(LIFE, "function atlasTailDraw(tail, bend, stretch) {", "\n  }")
    assert "shown.body !== d.body" in draw
    assert "shown.silk !== d.silk" in draw and "shown.stream !== d.stream" in draw and "shown.filaments !== d.filaments" in draw
