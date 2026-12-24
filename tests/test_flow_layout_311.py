"""Source text: our own flowchart layout (L-documents-311), run in node with the diagram model and the builder's box reader.

Owner 2026-12-20: Mermaid laid a 40-block flowchart out again from nothing on every edit (100 to 174 ms in one task),
so a plain flowchart is laid out by `frontend/js/documents-flow-layout.js`: layered, the ranks above an edit kept as
they were, Mermaid's ids and classes in the SVG so the builder reads it as before. Anything it does not draw goes to
Mermaid (`draw` returns null).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import shared_js

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
NODE = shutil.which("node") or "/opt/node22/bin/node"


def _forty(extra: str = "") -> str:
    src = "flowchart TD\n"
    for i in range(40):
        src += f"  N{(i - 1) // 2} --> N{i}[Step {i} of the plan]\n" if i else "  N0([Start])\n"
    return src + extra


def _run(body: str, tmp_path: Path):
    if not Path(NODE).exists() and not shutil.which("node"):  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not installed")
    model = (JS / "documents-mermaid.js").read_text(encoding="utf-8")
    region = model[model.index("// DIAGRAM-MODEL-BEGIN") : model.index("// DIAGRAM-MODEL-END")]
    script = (
        shared_js()
        + region
        + "\n"
        + (JS / "diagram-picture.js").read_text(encoding="utf-8")
        + f"\nconst F = require({json.dumps(str(JS / 'documents-flow-layout.js'))});\n"
        + "F.measure = (t) => t.length * 8.5;\n"
        + body
    )
    path = tmp_path / "flow.js"
    path.write_text(script, encoding="utf-8")
    out = subprocess.run([NODE, str(path)], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def _places(svg: str) -> dict:
    return {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(r'id="mmd-flow-flowchart-([\w-]+)-\d+" transform="translate\((-?[\d.]+), (-?[\d.]+)\)', svg)}


def test_adding_a_block_to_forty_lays_out_only_its_rank_and_below_under_50_ms(tmp_path):
    before, after = _forty(), _forty("  N39 --> N40[New block]\n")
    got = _run(
        f"""
        const first = F.draw({json.dumps(before)}, {{}}, diagramModel);
        const times = [];
        let next;
        for (let i = 0; i < 5; i++) {{
          F.memo.length = 0; F.draw({json.dumps(before)}, {{}}, diagramModel);
          const t = performance.now(); next = F.draw({json.dumps(after)}, {{}}, diagramModel); times.push(performance.now() - t);
        }}
        F.memo.length = 0;
        const whole = F.draw({json.dumps(after)}, {{}}, diagramModel);
        process.stdout.write(JSON.stringify({{ first: first.svg, next: next.svg, kept: next.kept, wholeKept: whole.kept, worst: Math.max(...times) }}));
        """,
        tmp_path,
    )
    assert got["worst"] < 50, got["worst"]
    # N39 is on rank 5: ranks 0 to 5 are kept, only the new rank is laid out, and no block above the edit moved.
    assert got["kept"] == 6 and got["wholeKept"] == 0
    old, new = _places(got["first"]), _places(got["next"])
    assert len(old) == 40 and len(new) == 41
    assert all(new[k] == old[k] for k in old), [k for k in old if new[k] != old[k]]
    assert new["N40"][1] > new["N39"][1] and new["N40"][0] == new["N39"][0]


def test_the_builder_reads_the_picture_as_it_reads_mermaids(tmp_path):
    src = (
        "flowchart TD\n  A([Start here]) --> B{Is it?}\n  B -->|yes| C[(Db)]\n  B -->|no| D((Circle))\n"
        "  C ==> E{{Hex}}\n  D -.-> F[/Para/]\n  E <--> G[Done<br/>two lines]\n  F --- G\n  A --> G\n"
    )
    got = _run(
        f"""
        const r = F.draw({json.dumps(src)}, {{ primaryColor: "#123456", lineColor: "#654321" }}, diagramModel);
        const b = diagramModel.picture.boxes(r.svg);
        process.stdout.write(JSON.stringify({{ svg: r.svg, ids: b.boxes.map((x) => x.id), sizes: b.boxes.map((x) => [x.w, x.h]), edges: b.edges.map((e) => [e.id, e.pts.length]), vb: b.vb }}));
        """,
        tmp_path,
    )
    assert got["ids"] == list("ABCDEFG")
    assert all(w > 40 and h > 30 for w, h in got["sizes"])
    assert [e for e, _ in got["edges"]] == ["L_A_B_0", "L_B_C_0", "L_B_D_0", "L_C_E_0", "L_D_F_0", "L_E_G_0", "L_F_G_0", "L_A_G_0"]
    assert all(n >= 2 for _, n in got["edges"])
    svg = got["svg"]
    assert "#123456" in svg and "#654321" in svg and 'aria-roledescription="flowchart-v2"' in svg
    # Words are tspans in a text (the screen-reader line reads them), a two-line block has two rows, edges carry their style classes.
    assert svg.count('class="text-outer-tspan row"') >= 9 and ">two lines<" in svg
    assert "edge-thickness-thick" in svg and "edge-pattern-dotted" in svg and "marker-start=" in svg
    assert "<script" not in svg and " style=" not in svg


def test_each_direction_runs_its_own_way(tmp_path):
    got = _run(
        """
        const out = {};
        for (const d of ["TD", "BT", "LR", "RL"]) {
          const b = diagramModel.picture.boxes(F.draw(`flowchart ${d}\\n  A --> B\\n  B --> C\\n`, {}, diagramModel).svg).boxes;
          out[d] = b.map((x) => [x.x, x.y]);
        }
        process.stdout.write(JSON.stringify(out));
        """,
        tmp_path,
    )
    (a, b, c) = got["TD"]
    assert a[1] < b[1] < c[1]
    (a, b, c) = got["BT"]
    assert a[1] > b[1] > c[1]
    (a, b, c) = got["LR"]
    assert a[0] < b[0] < c[0]
    (a, b, c) = got["RL"]
    assert a[0] > b[0] > c[0]


def test_what_it_does_not_draw_goes_to_mermaid(tmp_path):
    sources = [
        "flowchart TD\n  A --> B\n  B --> A\n",  # a cycle has no ranks
        "flowchart TD\n  A --> A\n",
        "flowchart TD\n  subgraph x\n    A\n  end\n",
        "flowchart TD\n  A --> B\n  classDef hot fill:#f00\n  class A hot\n",
        'flowchart TD\n  A["`**bold**`"] --> B\n',
        "flowchart TD\n  A[a <b>b</b>] --> B\n",
        "flowchart TD\n  A --> B\n  style A fill:#f00\n",
        "%%{init: {'theme': 'forest'}}%%\nflowchart TD\n  A --> B\n",
        "flowchart TD\n  A --o B\n",
        "flowchart TD\n  A --> B\n  A --> B\n",
        "sequenceDiagram\n  A->>B: hi\n",
    ]
    got = _run(f"process.stdout.write(JSON.stringify({json.dumps(sources)}.map((s) => F.draw(s, {{}}, diagramModel))));", tmp_path)
    assert got == [None] * len(sources)
    drawn = _run('process.stdout.write(JSON.stringify(!!F.draw("%% a note\\ngraph LR\\n  A --> B\\n  click A \\"https://example.com\\"\\n  style B fill:#dff1d3,stroke:#7ec850,color:#1a1a1a\\n", {}, diagramModel)));', tmp_path)
    assert drawn is True


def test_the_page_asks_for_the_layout_before_the_disk_and_the_frame():
    draw = (JS / "mermaid-draw.js").read_text(encoding="utf-8")
    request = draw[draw.index("  function mermaidRequest(") : draw.index("  //: A source neither cache holds")]
    assert 'lazyScript("/js/documents-flow-layout.js")' in request
    assert request.index("flowLayout?.draw") < request.index("mermaidDisk.get") < request.index("mermaidDrawn(")
