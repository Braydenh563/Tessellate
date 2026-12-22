"""Source text: which switch starts on is markup; the layout and the names run here in node. How calm the Force map
is at rest, in numbers. The owner, 2026-12-22: "my graph looks really busy again".

"Again": 0.3.31 and INBOX 693 had set hubs only by default; then a rule asked for every name on a map of 100 notes
or fewer, after an audit read bare dots as a fault. On 42 notes that was 39 names, ten grey leaders that read as
links, 17 names over lines and a cloud over 34% of the free width. These are the numbers that keep it from coming
back a third time; `scratchpad/ui-sweeps/graphcalm.js` measures the same in the running app. A bare dot is the
design (zoom, hover, focus, search and Text fade name it): an audit that reads it as a fault is answered here.
"""

import json
import math
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_scope import canvas_text
from tests.test_graph_label_clarity import PLACE, _run

ROOT = Path(__file__).resolve().parent.parent
CANVAS = canvas_text()


def _function(name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", CANVAS).start() + 1
    return CANVAS[start : CANVAS.index("\n}\n", start) + 2]


def _count(notes: int, w: int, h: int, shape: str = "false") -> int:
    share = re.search(r"\nconst GC_LABEL_LANDMARK_SHARE = ([\d.]+);", CANVAS).group(1)
    s = f"{{ nodes: Array({notes}), dims: {{ w: {w}, h: {h} }} }}"
    return _run(f"const GC_LABEL_LANDMARKS = 12, GC_LABEL_LANDMARK_SHARE = {share};" + _function("gcLandmarkCount") + f"console.log(JSON.stringify(gcLandmarkCount({s}, {str(notes > 300).lower()}, {shape})));")


@pytest.mark.parametrize(("notes", "w", "h"), [(42, 1262, 641), (42, 1902, 981), (100, 1262, 641), (120, 1902, 981), (42, 362, 698)])
def test_past_twenty_notes_at_most_two_in_five_are_asked_for_by_name(notes: int, w: int, h: int) -> None:
    asked = _count(notes, w, h)
    assert 5 <= asked <= notes * 0.4
    assert asked * 28000 <= max(w * h, 5 * 28000), "more names than the canvas has room for"


def test_a_big_map_asks_for_its_twelve_hubs() -> None:
    assert _count(2000, 1262, 641) == 12


REST = PLACE + "const GC_REST_SPOTS = " + re.search(r"\nconst GC_REST_SPOTS = (\d+);", CANVAS).group(1) + ";\n"


def _name(i: int, x: float, y: float, w: float = 90) -> dict:
    def at(dx: float, dy: float) -> dict:
        return {"x": x + dx, "y": y + dy, "left": x + dx - w / 2, "right": x + dx + w / 2, "top": y + dy - 8, "bottom": y + dy + 8}

    return {"id": i, "rank": 2, "force": False, "landmark": True, "cand": True, "rest": True, **at(0, 18), "alts": [at(0, -18), at(w / 2 + 10, 0), at(-w / 2 - 10, 0)]}


def test_at_rest_a_name_stands_clean_beside_its_dot_or_not_at_all() -> None:
    """60 seeded notes, 45 lines: every name placed touches its own dot, no other dot and no line."""
    rng = random.Random(1222)
    notes = [(i, rng.uniform(0, 1200), rng.uniform(0, 600)) for i in range(60)]
    lines = [(*notes[rng.randrange(60)][1:], *notes[rng.randrange(60)][1:]) for _ in range(45)]
    script = REST + f"""
const lines = {json.dumps(lines)};
const hits = (b) => lines.filter(([x1, y1, x2, y2]) => {{ for (let i = 0; i <= 400; i++) {{ const x = x1 + (x2 - x1) * i / 400, y = y1 + (y2 - y1) * i / 400; if (x > b.left && x < b.right && y > b.top && y < b.bottom) return true; }} return false; }}).length;
const out = gcPlaceLabels({json.dumps([_name(*n) for n in notes])}, {json.dumps([{"id": i, "x": x, "y": y, "r": 6} for i, x, y in notes])}, hits, [], null, 12);
console.log(JSON.stringify(out.map((b) => ({{ ...b, lines: hits(b) }}))));
"""
    out = _run(script)
    assert 6 <= len(out) <= 12
    for box in out:
        assert box["lines"] == 0 and "lead" not in box
        for i, x, y in notes:
            gap = math.hypot(max(box["left"] - x, 0, x - box["right"]), max(box["top"] - y, 0, y - box["bottom"])) - 6
            assert gap <= 12 if i == box["id"] else gap >= 0, (box["id"], i, gap)


def _settle(aspect: float, frame: float, **extra: object) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    rng = random.Random(42)
    nodes = [{"id": i, "group": f"g{i % 6}"} for i in range(42)]
    edges = [{"source": rng.randrange(28), "target": rng.randrange(28), "kind": "link"} for _ in range(40)]
    edges = [e for e in edges if e["source"] != e["target"]]
    world = {"left": -1200, "top": -1200, "right": 1200, "bottom": 1200, "aspect": aspect, "frame": frame}
    scenario = {"nodes": nodes, "edges": edges, "world": world, "ticks": 900, "warm": True, **extra}
    run = subprocess.run([node, str(ROOT / "tests/_graph_worker_harness.js")], input=json.dumps(scenario), capture_output=True, text=True, timeout=90)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)["positions"]


def test_a_dragged_map_keeps_its_drawn_out_width() -> None:
    """The forces rest nearer a circle: without `frameTick` four drags take these 42 notes from 1,061 units wide to 599."""
    drags = [{"id": i, "dx": 70, "dy": 70} for i in (3, 9, 14, 20)]
    rest, moved = (_settle(0.51, 0.41, **extra) for extra in ({}, {"drags": drags}))
    assert moved != rest, "the drags did nothing"
    wide = [max(p[0] for p in at.values()) - min(p[0] for p in at.values()) for at in (rest, moved)]
    assert wide[1] >= wide[0] * 0.88, wide


def test_loose_notes_of_one_category_stand_in_a_block_not_a_column() -> None:
    """A twelfth of the ring holds one seat or two: nine loose notes ran 264 units outward (508 on the 120-note map) and
    took the zoom with them; in a block they are 122 deep."""
    nodes = [{"id": 100 * c + i, "group": f"g{c}"} for c in range(12) for i in range(3)]
    nodes += [{"id": 5000 + i, "group": "g0"} for i in range(9)]
    edges = [{"source": 100 * c, "target": t, "kind": "link"} for c in range(12) for t in (100 * c + 1, 100 * c + 2, 100 * ((c + 1) % 12))]
    at = _settle(0.51, 0.41, nodes=nodes, edges=edges)
    ys = [at[str(5000 + i)][1] for i in range(9)]
    assert max(ys) - min(ys) < 190, ys


def _shape(at: dict) -> float:
    xs, ys = [p[0] for p in at.values()], [p[1] for p in at.values()]
    return (max(ys) - min(ys)) / (max(xs) - min(xs))


@pytest.mark.parametrize(("aspect", "frame"), [(0.51, 0.41), (1.93, 1.6)])
def test_the_settled_cloud_takes_the_free_canvas_shape(aspect: float, frame: float) -> None:
    """Wide on a desktop, tall on a phone: within a third of the frame's own ratio (2.4 times off before)."""
    got = _shape(_settle(aspect, frame))
    assert frame / 1.34 <= got <= frame * 1.34, got


def test_names_stand_on_no_box_and_the_key_is_one_row() -> None:
    page = (ROOT / "frontend/surfaces/graph.html").read_text(encoding="utf-8")
    assert re.search(r'id="graph-label-plates"(?! checked)', page)
    legend = "".join((ROOT / f"frontend/js/graph-canvas-{part}.js").read_text(encoding="utf-8") for part in ("legend", "key"))
    assert "legend-folded" in legend and ":not(.legend-folded)" in legend, "a folded chip is off the arrow keys' walk"


def test_a_name_never_ends_in_half_a_word() -> None:
    """The server's own 40-character cut fell inside a word ("on the book club li..."), and a kept end could stop on "to the"."""
    clip = "const clipText = (t, n) => (t.length > n ? t.slice(0, n - 1) + '…' : t);\nconst GC_LABEL_SMALL_WORDS = new Set(['to', 'the', 'a', 'and']);\n"
    names = ["Notes from the talk on the book club li...", "Why I changed the raised beds over a we...", "Thinking..."]
    out = _run(clip + _function("gcLabelCut") + f"console.log(JSON.stringify({json.dumps(names)}.map((n) => gcLabelCut(n, 56))));")
    assert out == ["Notes from the talk on the book club…", "Why I changed the raised beds over…", "Thinking..."]
    twins = ["Checklist before the long ride to the", "Checklist before the long walk to the"]
    tail = clip + _function("gcLabelCut") + _function("gcLabelTail")
    tail += f"const s = {{ nodes: {json.dumps(twins)}.map((preview) => ({{ preview }})) }}; console.log(JSON.stringify(s.nodes.map((n) => gcLabelTail(n.preview, gcLabelCut(n.preview, 18), 18, s))));"
    ride, walk = _run(tail)
    assert ride.endswith("ride") and walk.endswith("walk"), (ride, walk)
