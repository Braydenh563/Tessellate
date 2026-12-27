"""Source text: the functions are lifted out of the frontend files and run in node. A Tree or Treemap says what each thing is without a press (tester, 2026-12-27: whole categories as bare dots, "Design notes 1..." cut).

The queue, the treemap's seat and the box floor are pure; each is run in node out of its own file.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"


def _indented(file: str, name: str) -> str:
    text = (JS / file).read_text(encoding="utf-8")
    start = re.search(rf"\n  function {name}\(", text).start() + 1
    return text[start : text.index("\n  }\n", start) + 4]


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_every_category_of_a_list_gets_names_before_one_gets_all_of_its_own() -> None:
    keyed = [{"rank": 2, "node": {"id": i, "category": "A" if i < 400 else "B"}} for i in range(402)]
    keyed.append({"rank": 0, "node": {"id": 900, "category": "A"}})
    turns = _indented("graph-canvas-frame-more.js", "gcTakeTurns")
    out = _run(turns + f"console.log(JSON.stringify(gcTakeTurns({json.dumps(keyed)}).slice(0, 5).map((k) => k.node.id)))")
    assert out == [900, 0, 400, 1, 401], out


SEAT = """
const GC = { gcDotR: () => 4, gcLabelWidth: (t) => t.length * 6 };
"""


def test_a_treemap_name_cut_like_its_neighbours_keeps_the_end_that_differs() -> None:
    names = [f"Design notes {i}: layout and spacing" for i in (1, 12, 13)]
    script = SEAT + _indented("graph-canvas-frame.js", "gcTreemapSeat") + _indented("graph-canvas-frame.js", "gcWrapName") + _indented("graph-canvas-frame.js", "gcTellApart") + f"""
const nodes = {json.dumps(names)}.map((preview, i) => ({{ id: i, preview, category: "Design", x: 0, y: 0, cell: {{ right: 100, h: 16 }} }}));
const s = {{ nodes, tree: {{ treemap: [{{ category: "Design", x1: 100 }}] }} }};
console.log(JSON.stringify(nodes.map((n) => {{
n._labelText = n.preview; n._labelWidth = n.preview.length * 6; gcTreemapSeat(s, n, 12, 0); return n._labelText; }})));
"""
    shown = _run(script)
    assert len(set(shown)) == 3, shown
    assert [re.search(r"\d+", name).group() for name in shown] == ["1", "12", "13"], shown


def test_a_category_of_two_notes_still_has_a_box_a_name_fits_in() -> None:
    graph = (JS / "graph-layout.js").read_text(encoding="utf-8")
    start = graph.index("\nfunction layoutTreemap(") + 1
    body = graph[start : graph.index("\n}\n", start) + 2]
    d3 = json.dumps(str(ROOT / "frontend" / "vendor" / "d3.v7.min.js"))
    script = f"const d3 = require({d3});\n{body}" + """
const counts = { Design: 80, Reading: 70, Home: 60, Ideas: 64, Meetings: 60, Recipes: 44, Travel: 33, Shed: 2 };
const nodes = [];
for (const [category, n] of Object.entries(counts)) for (let i = 0; i < n; i++) nodes.push({ id: nodes.length + 1, category, preview: "x" });
const shed = layoutTreemap(nodes, 1330, 640).treemap.find((c) => c.category === "Shed");
console.log(JSON.stringify([shed.x1 - shed.x0, shed.y1 - shed.y0, shed.count]));
"""
    width, height, count = _run(script)
    assert width >= 60 and height >= 60 and count == 2, (width, height)


def test_names_alike_at_both_ends_show_the_part_that_differs() -> None:
    """A Tree cuts in the middle, so "Design notes 1: layout and spacing" and eighty like it all read "Design...spacing"."""
    names = [f"Design notes {n}: layout and spacing" for n in (1, 2, 30)]
    script = "const GC_LABEL_SMALL_WORDS = new Set(['and']);\nconst clipText = (t, n) => (t.length > n ? t.slice(0, n - 1) + '…' : t);\n"
    script += _indented("graph-canvas-overlays.js", "gcLabelCut") + _indented("graph-canvas-overlays.js", "gcLabelTail")
    script += f"const s = {{ nodes: {json.dumps(names)}.map((preview) => ({{ preview }})) }};\n"
    script += "console.log(JSON.stringify(s.nodes.map((n) => gcLabelTail(n.preview, gcLabelCut(n.preview, 16), 16, s))));"
    got = _run(script)
    assert len(set(got)) == 3 and all(str(n) in name for n, name in zip((1, 2, 30), got)), got
