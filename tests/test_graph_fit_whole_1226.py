"""Source text: functions are cut from the scripts and run in node; the frames are measured in the browser by
`scratchpad/ui-sweeps/graphfitlayouts.js`.

The owner, 2026-12-26: "tree graph gets cut off at the top when fitted and is quite to the right. some graphs clash with
the zoom buttons." One safe area (`gcFitInsets`) for every layout, the drawing centred in it. Replaces
test_graph_tree_minimap_fold_6400.py (L-graph-6400: 75 notes at 1280x800 panned because the minimap's column took 186
of 1262 px, so the minimap folded itself): a map seen whole hides the minimap, so no layout keeps a column for it now.
What that file guarded, a tree that can be seen whole is, is held here without the folding.
"""

import json
import re
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text, with_pieces
from tests._js_scope import canvas_text
from tests.test_graph_tree_wrap_l100 import _run as tree_wrap

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")
GRAPH = with_pieces("graph.js")
CANVAS = canvas_text()


def _const(name: str) -> str:
    return re.search(rf"\nconst {name} = [^;]+;", GRAPH).group(0)


def _function(text: str, name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


def _node(script: str):
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _laid(counts, width, height, fit_whole=False):
    return tree_wrap(f"""(() => {{
      globalThis.gcTab = {{ fitWhole: {json.dumps(fit_whole)} }};
      const root = {{ kids: {json.dumps(counts)}.map((n) => ({{ kids: Array.from({{ length: n }}, () => ({{ kids: [] }})) }})) }};
      const laid = d3.hierarchy(root, (d) => d.kids);
      gcLayouts.treeWrap.layout(laid, {width}, {height}, 34, 235);
      const cards = laid.children.map((c) => Math.round(c.y));
      return {{ whole: laid.whole, columns: new Set(cards).size }};
    }})()""")


def test_seventy_five_notes_are_seen_whole_with_the_minimap_open():
    """1280x800, the room its bars leave: before, 25 notes were off the map until the minimap folded."""
    assert _laid([17, 12, 10, 9, 11, 9, 7], 1200, 558) == {"whole": True, "columns": 1}


def test_a_phone_opens_on_a_part_and_fit_shows_it_all():
    counts = [17, 12, 10, 9, 11, 9, 7]
    assert _laid(counts, 330, 560)["whole"] is False
    #: The layout says it shows a part; pressing Fit lays it out again (`graphFitWhole`), and that one is framed whole.
    assert "gcTab.tree?.whole === false" in _function(GRAPH, "graphFitWhole")
    wrap = frontend_text("graph-tree-wrap.js")
    assert "both >= WHOLE || (own && gcTab.fitWhole) ? both" in wrap


FIT = "\n".join(
    [
        *(_const(name) for name in ("GRAPH_FIT_MARGIN", "GRAPH_FIT_MAX_ZOOM", "GRAPH_FIT_FLOOR", "GRAPH_FIT_OVER_SHARE")),
        _function(GRAPH, "graphFitFrame"),
        _function(GRAPH, "graphFitClear"),
    ]
)


def test_room_is_kept_for_the_minimap_only_while_it_shows():
    """Every note in view hides the minimap: a dot in its corner stays, and the map keeps its size and its middle."""
    got = _node(
        FIT
        + """
const insets = { left: 0, right: 0, top: 0, bottom: 0, corner: { left: 4, top: 50, right: 190, bottom: 186 } };
const box = { minX: 0, maxX: 900, minY: 0, maxY: 500 };
const nodes = [{ x: 0, y: 60 }, { x: 260, y: 90 }, { x: 900, y: 500 }];
const fit = graphFitFrame(box, 1262, 701, insets, null);
const run = (fit, all) => graphFitClear(fit, box, 1262, 701, insets, null, nodes, () => 6, 0.1, all);
const near = { k: 2, x: -400, y: -100 };
console.log(JSON.stringify([fit, run(fit, true), run(fit, false), run(near, true)]));
"""
    )
    fit, whole, part, off = got
    assert whole == fit
    assert part != fit, "a fit of some of the notes still clears it"
    assert off != {"k": 2, "x": -400, "y": -100}, "zoomed in past the edge, the minimap is there again"


def test_a_map_off_its_middle_is_framed_again_whatever_its_size():
    assert "< 16 && gcStands(" in _function(CANVAS, "gcBalanceFit")
    out = _node(
        _function(CANVAS, "gcOffMiddle")
        + _function(CANVAS, "gcNearFrame")
        + """
const box = { minX: -100, maxX: 100, minY: -100, maxY: 100 }, t = { x: 0, y: 0, k: 1 };
console.log(JSON.stringify([
  gcNearFrame({ x: 0, y: 0, k: 1.03 }, t, box, true),
  gcNearFrame({ x: 40, y: 0, k: 1.03 }, t, box, true),
  gcNearFrame({ x: 0, y: 0, k: 1.03 }, t, box, false),
]));"""
    )
    assert out == [True, False, False]  # a little small and centred stays; 40 px off its middle does not


def test_every_overlay_of_the_map_is_in_the_one_list():
    """The zoom buttons were clear only while the key stood beside them."""
    fit = CANVAS[CANVAS.index("const GC_FIT_OVERLAYS = [") :]
    fit = fit[: fit.index("];")]
    for part in ("> .dock", ".graph-legend-row", "#graph-selection-dock", "#graph-minimap", "#graph-zoom"):
        assert part in fit, part
    assert "gcTreeFoldingMinimap" not in GRAPH + CANVAS and "_autoFold" not in GRAPH + CANVAS


def test_a_hidden_minimap_lets_the_pointer_through():
    """It popped up over the note under it."""
    css = frontend_text("../css/02-chat-graph.css")
    rule = css[css.index(".graph-minimap-redundant:not(:hover):not(:focus-within)") :]
    assert "pointer-events: none" in rule[: rule.index("}")]


def test_a_treemap_box_names_the_notes_it_has_room_for():
    layout = frontend_text("graph-layout.js")
    start = layout.index("  function treemapRows(")
    rows = layout[start : layout.index("\n  }\n", start) + 4]
    got = _node(
        f"const line = 22;\n{rows}\n"
        "console.log(JSON.stringify([treemapRows(9, 420, 220), treemapRows(400, 420, 220), treemapRows(3, 90, 200)]));"
    )
    few, many, thin = got
    assert few["head"]["n"] == 9 and "rest" not in few, "every note of a small category is a named row"
    assert few["head"]["cell"]["w"] >= 130 and few["head"]["cell"]["h"] >= 20
    head, rest = many["head"], many["rest"]
    assert head["n"] + rest["n"] == 400 and head["named"] and not rest["named"]
    assert rest["top"] >= head["cell"]["h"] * head["rows"] - 0.01, "the dots start under the named rows"
    assert thin["head"]["n"] + thin.get("rest", {"n": 0})["n"] == 3
