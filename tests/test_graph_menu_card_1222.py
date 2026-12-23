"""Source text: which rows and inks a menu or a line is given is data; the placing and the physics run here in node.

The note's right-click menu, the hover card's place, the mark of a link with a reason, and a restored map under a
drag (L-graph-2750, 2751, 2752, 2754, 2801).
"""

import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_graph_calm_1222 import _settle

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend/js"
CARD = (JS / "graph-canvas-card.js").read_text(encoding="utf-8")
MORE = (JS / "graph-popup-more.js").read_text(encoding="utf-8")


def _node(script: str) -> object:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def _fn(text: str, name: str, indent: str = "  ") -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index(f"\n{indent}}}\n", start) + len(indent) + 3]


def test_a_notes_menu_goes_from_reading_to_the_bin() -> None:
    order = json.loads(re.search(r"const GRAPH_ACTION_GROUPS = (\[[^\]]*\]);", MORE).group(1))
    assert order == ["read", "link", "map", "keep"]
    body = MORE[MORE.index("function graphPopupActionList(") : MORE.index("function renderGraphPopupActions(")]
    rows = re.findall(r'key: "(\w+)",\s+group: "(\w+)"', body)
    assert {group for _, group in rows} == set(order), "a row in no group is a row in no menu"
    assert [key for group in order for key, g in rows if g == group][-1] == "bin"
    assert 'word: "Link",' not in body, "Link beside Link to… does not say which is which"
    menu = _fn((JS / "graph-canvas-select.js").read_text(encoding="utf-8"), "gcShowNodeMenu")
    assert 'item.group === "keep"' in menu and "s.noteMenu = openMenuAtPoint(" in menu
    assert "!gcCardWaits(s)" in _fn(CARD, "gcHoverCardFrame"), "no card opens beside its own note's menu"


def _place(lit: list[dict], sx: float = 600, sy: float = 300) -> dict:
    spot = {"sx": sx, "sy": sy, "r": 8, "w": 285, "h": 185, "gap": 12, "floor": 12, "foot": 600, "dims": {"w": 1200, "h": 600}}
    return _node(_fn(CARD, "gcCardPlace") + f"console.log(JSON.stringify(gcCardPlace({json.dumps(spot)}, null, () => {json.dumps(lit)})));")


def _box(x: float, y: float) -> dict:
    return {"left": x - 48, "right": x + 48, "top": y - 6, "bottom": y + 28}


def _hidden(at: dict, lit: list[dict]) -> int:
    return sum(at["left"] < b["right"] and at["left"] + 285 > b["left"] and at["top"] < b["bottom"] and at["top"] + 185 > b["top"] for b in lit)


def test_the_hover_card_leaves_the_notes_it_lights_in_sight() -> None:
    assert _place([]) == {"left": 620, "top": 207.5}, "right of the dot when nothing is in the way"
    lit = [_box(760, 240), _box(800, 330), _box(700, 380)]
    assert _hidden({"left": 620, "top": 207.5}, lit) == 3 and _hidden(_place(lit), lit) == 0
    low = _place([], sy=560)
    assert low["top"] + 185 <= 588, "clear of the legend at the foot"
    rng = random.Random(7)
    before = after = 0
    for _ in range(40):
        lit = [_box(600 + rng.uniform(-260, 260), 300 + rng.uniform(-200, 200)) for _ in range(5)]
        at = _place(lit)
        assert not (at["left"] < 608 and at["left"] + 285 > 592 and at["top"] < 308 and at["top"] + 185 > 292), "never over its own dot"
        before += _hidden({"left": 620, "top": 207.5}, lit)
        after += _hidden(at, lit)
    assert after <= before / 2, (before, after)


def test_a_reason_is_weight_not_a_hue() -> None:
    canvas = (JS / "graph-canvas.js").read_text(encoding="utf-8")
    look = re.search(r"const GC_EDGE_REASONED = \{ width: ([\d.]+), alpha: ([\d.]+), dash: null, colour: \"(\w+)\" \};", canvas)
    plain = re.search(r"\n    link: \{ width: ([\d.]+), alpha: 1, dash: null, colour: \"ink\" \}", canvas)
    assert look.group(3) == "ink" and float(look.group(1)) >= 1.8 * float(plain.group(1))
    css = (ROOT / "frontend/css/graph-lazy.css").read_text(encoding="utf-8")
    swatch = css[css.index("\n.legend-line-reasoned {") :]
    assert "border-top-width: 4px" in swatch[: swatch.index("}")], "the key shows the same mark"


def _width(at: dict) -> float:
    return max(p[0] for p in at.values()) - min(p[0] for p in at.values())


def test_a_restored_map_keeps_its_shape_when_dragged() -> None:
    rest = _settle(0.51, 0.41)
    nodes = [{"id": i, "group": f"g{i % 6}", "x": rest[str(i)][0], "y": rest[str(i)][1]} for i in range(42)]
    drags = [{"id": i, "dx": 70, "dy": 70} for i in (3, 9, 14, 20)]
    moved = _settle(0.51, 0.41, nodes=nodes, alpha=0, warm=False, drags=drags)
    assert moved != rest, "the drags did nothing"
    assert _width(moved) >= _width(rest) * 0.88, (_width(rest), _width(moved))


def test_a_note_card_on_a_small_map_shows_most_of_a_note() -> None:
    popup = (JS / "graph-popup.js").read_text(encoding="utf-8")
    out = _node(_fn(popup, "graphPopupCap", "") + "console.log(JSON.stringify([graphPopupCap(430, false, 483), graphPopupCap(785, false, 900)]));")
    assert out[0] >= 400 and out[1] == 471


def test_a_phones_plate_hides_the_fewest_dots() -> None:
    canvas = (JS / "graph-canvas.js").read_text(encoding="utf-8")
    assert "box.plated && fewestDots(spots.filter((spot) => !clashes(spot)))" in _fn(canvas, "gcPlaceLabels")
