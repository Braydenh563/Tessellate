"""Source text: the functions are cut from the scripts and run in node; the frame is measured in the browser.

L-graph-6400: at 1280x800 the Tree of 75 notes panned (25 notes off the map) while the minimap's column took 186 of
its 1262 px. The minimap now folds to its button when that alone lets the tree be seen whole, unless the person has
chosen open or folded themselves."""

import json
import shutil
import subprocess

import pytest
from tests._app_js import with_pieces
from tests._repo_files import ROOT
from tests.test_graph_tree_wrap_l100 import _run as tree_wrap

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _cut(source: str, start: str) -> str:
    at = source.index(start)
    close = "\n  };\n" if "=>" in start else "\n  }\n"
    return source[at : source.index(close, at) + len(close)]


def _node(script: str):
    return json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_layout_says_whether_the_tree_can_be_seen_whole():
    body = """(() => { globalThis.fits = (W, H) => {
      const root = { kids: [17, 12, 10, 9, 11, 9, 7].map((n) => ({ kids: Array.from({ length: n }, () => ({ kids: [] })) })) };
      const laid = d3.hierarchy(root, (d) => d.kids);
      gcLayouts.treeWrap.layout(laid, W, H, 34, 235);
      return laid.whole;
    }; })()"""
    assert tree_wrap(f"({body}, [fits(1025, 558), fits(1175, 558)])") == [False, True]


def _fold(pref, whole_folded: bool, kind: str = "tree"):
    fold = _cut(with_pieces("graph.js"), "  box._autoFold = (fold) => {")
    choose = _cut((ROOT / "frontend/js/graph-canvas-render.js").read_text(encoding="utf-8"), "  function gcTreeFoldingMinimap(")
    return _node(f"""
const classes = new Set();
const box = {{ dataset: {{}}, classList: {{ contains: (c) => classes.has(c) }} }};
const apply = (on) => on ? classes.add("graph-minimap-folded") : classes.delete("graph-minimap-folded");
const document = {{ getElementById: () => box }};
const prefs = {{ get: () => {json.dumps(pref)} }};
const GRAPH_MINIMAP_FOLD_KEY = "k";
{fold}
{choose}
const s = {{ layoutKind: "{kind}" }};
const build = () => ({{ whole: classes.size ? {json.dumps(whole_folded)} : false }});
const first = gcTreeFoldingMinimap(s, build);
const state = [first.whole, classes.size];
s.layoutKind = "force";
gcTreeFoldingMinimap(s, () => null);
console.log(JSON.stringify([...state, classes.size]));
""")


def test_it_folds_when_that_shows_the_tree_whole_and_opens_again_for_another_layout():
    assert _fold(None, True) == [True, 1, 0]


def test_it_stays_open_when_folding_would_not_help():
    assert _fold(None, False) == [False, 0, 0]


@pytest.mark.parametrize("pref", ["0", "1"])
def test_a_choice_the_person_made_is_left_alone(pref):
    assert _fold(pref, True) == [False, 0, 0]
