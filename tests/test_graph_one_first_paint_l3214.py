"""Source text: a paint needs a canvas, so the two decisions are lifted out and run under node (L-general-3214).

The Graph's first visit painted 2,000 notes whole two or three times on a slow computer.

A camera nudged a few pixels to balance the fit read every panel as moved (a panel's box is kept in the map's
units), so every name was seated again and the map painted again for it. The kept names now stay while nothing is
in their way. The first frame after a settle's light ones only seats the names. Measured by
`scratchpad/ui-sweeps/graphfirstpaint.js`; the two decisions run here under node."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from tests.test_graph_hover_fade import needs_node

JS = Path(__file__).resolve().parent.parent / "frontend/js"


def _fn(file: str, name: str) -> str:
    found = re.search(rf"^  function {name}\(.*?^  \}}", (JS / file).read_text(encoding="utf-8"), re.S | re.M)
    assert found, name
    return found.group(0)


def _node(script: str):
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)


#: One name at 100 px right of the corner, a panel along the canvas's bottom and a topic's plate on the map, at zoom 0.5.
SCENE = """
const notes = [{ id: 1, x: 200, y: 200 }];
const s = { byId: new Map(notes.map((n) => [n.id, n])) };
const box = (left, top, right, bottom) => ({ left, top, right, bottom });
const cam = (x, y, k = 0.5) => ({ x, y, k });
//: What `gcOverlayBoxes` does: a panel's place on the screen, in the map's units under this camera.
const panel = (t, l, top, r, b) => box((l - t.x) / t.k, (top - t.y) / t.k, (r - t.x) / t.k, (b - t.y) / t.k);
const frame = (t) => panel(t, 0, 0, 1000, 600);
const plate = box(900, 900, 1000, 940);
const was = cam(0, 0);
const kept = (walls, name = box(160, 210, 240, 230)) => ({
  k: was.k, t: was, walls, frame: frame(was), placed: [{ id: 1, x: 200, y: 220, ...name }], at: new Map([[1, [200, 200]]]),
});
const job = (t, blocked) => ({ s, f: { k: t.k, t }, frame: frame(t), blocked });
const bar = (t) => panel(t, 0, 560, 1000, 600);
"""


@needs_node
@pytest.mark.parametrize(
    ("case", "stays"),
    [
        ("kept([bar(was), plate]), job(cam(4, 9), [bar(cam(4, 9)), plate])", True),  # a nudge: the panel and the plate are where they were
        ("kept([bar(was)]), job(cam(4, 9), [bar(cam(4, 9)), panel(cam(4, 9), 0, 0, 20, 20)])", True),  # a new panel, clear of the name
        ("kept([bar(was)]), job(cam(4, 9), [bar(cam(4, 9)), panel(cam(4, 9), 90, 100, 140, 130)])", False),  # a new panel over the name
        ("kept([bar(was)]), job(cam(4, 9), [])", False),  # the panel closed: there is room for a name again
        ("kept([bar(was)]), job(cam(0, 455), [bar(cam(0, 455))])", False),  # moved under the panel
        ("kept([]), job(cam(-90, 0), [])", False),  # moved past the canvas's edge
        ("kept([bar(was)], box(160, 1130, 240, 1160)), job(cam(4, 2), [bar(cam(4, 2))])", True),  # seated in the way (always named): no worse there
    ],
)
def test_kept_names_stay_under_a_nudged_camera_while_nothing_is_in_their_way(case: str, stays: bool) -> None:
    """Source text, run: the decision is lifted out of the frame, which needs a live canvas."""
    more = "graph-canvas-frame-more.js"
    seat = "\n".join(_fn(more, name) for name in ("gcSeatMoved", "gcSeatClear"))
    assert _node(f"{seat}\n{SCENE}\nconsole.log(JSON.stringify(gcSeatClear({case})));") is stays


@needs_node
def test_only_the_first_frame_after_a_light_one_is_given_to_the_names() -> None:
    """Source text, run: the decision is lifted out of the frame, which needs a live canvas."""
    script = f"""
    const gcTickSnaps = (s) => s.drawCost > 8;
    {_fn("graph-canvas-scene.js", "gcSeatFirst")}
    const at = (more) => ({{ lightShown: true, drawCost: 30, hoveredId: null, ...more }});
    const s = at();
    console.log(JSON.stringify([
      [gcSeatFirst(s), gcSeatFirst(s)],
      [{{ layoutRunning: true }}, {{ dragNode: {{}} }}, {{ hoveredId: 3 }}, {{ drawCost: 3 }}, {{ lightShown: false }}, {{ paintMode: "rest" }}]
        .map((more) => gcSeatFirst(at(more))),
    ]));"""
    assert _node(script) == [[True, False], [False] * 6]


def test_source_text_the_reveal_waits_for_the_names_and_a_quiet_frame_leaves_the_picture() -> None:
    """Source text: the frame and the reveal timer need a live canvas; the sweep above measures them."""
    draw = _fn("graph-canvas-frame.js", "gcDraw")
    assert "else if (!over && !quiet) ctx.clearRect(" in draw
    assert "if (!over) gcFitThenReveal(s, placedLabels, quiet);" in draw
    after = _fn("graph-canvas-frame.js", "gcFitThenReveal")
    assert "s.revealAfterFit && !(s.fitCheck > 0) && !s.seatJob" in after
    assert "if (quiet && !s.seatJob) gcRequestDraw(s);" in after
    assert "(s.seatJob || s.drawQueued) && waits-- > 0" in _fn("graph-canvas-pane.js", "gcRevealAfterBalance")
