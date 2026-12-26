"""Source text: the step runs in node as written, cut from the app text; a real scroll cannot be run here.

L-general-1004: a companion leaning on a panel's side steps along that side, never into the panel.

The owner: "the in app companion is floating regardless of scroll and not perched"
(a screenshot of Atlas over the Notes list's words). Measured on the Notes list
in the rows view (1293x765): thrown against the list's left edge it leans on it
(x 200, the list's edge at 290); a scroll of 300 px let the cheap look find the
top bar's controls under its head, and `nameMarkBuddyStepAside` stepped it 128 px
along x, into the list, still posed as a lean on nothing. A lean's edge runs up
and down, so the step is along y.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

AV = "\n".join(frontend_text(n) for n in ("avatars.js", "companion-throw.js"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 2]


def _step(spot: str, blocked: str) -> dict:
    script = "\n".join(
        [
            "const NMB_W = 64, NMB_H = 92;",
            "const innerWidth = 1293, innerHeight = 765;",
            f"function nameMarkBuddyHits(x, y) {{ return {blocked}; }}",
            _fn("nameMarkBuddyStepAside"),
            f"console.log(JSON.stringify(nameMarkBuddyStepAside({spot}, [])));",
        ]
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


EDGE = "{ type: 'side', kind: 'side', left: 290, right: 1100, top: 52, bottom: 720 }"


@needs_node
def test_a_side_lean_blocked_at_its_place_moves_down_the_edge_and_keeps_its_x():
    spot = _step(f"{{ kind: 'yours', pose: 'lean', side: 'left', legs: '', x: 200, y: 88, edge: {EDGE} }}", "y < 120")
    assert spot["x"] == 200 and 120 <= spot["y"] <= 720 - 92, spot


@needs_node
def test_a_side_lean_never_leaves_its_edge_in_y():
    spot = _step(f"{{ kind: 'yours', pose: 'lean', side: 'left', legs: '', x: 200, y: 600, edge: {EDGE} }}", "true")
    assert spot["x"] == 200 and 52 <= spot["y"] <= 720 - 92, spot


def test_the_covering_look_moves_when_only_y_changed():
    text = frontend_text("avatars-place.js")
    assert "if (aside.x !== here.x || aside.y !== here.y) nameMarkBuddyMoveTo(buddy, aside);" in text
