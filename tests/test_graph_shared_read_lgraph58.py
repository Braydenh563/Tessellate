"""Source text: the two readers live in a boot script and a lazy one, so `fetchDashGraph` is lifted and run under node with a stub `apiJson`.

L-graph-58 (the rest): a tab open asked for /graph?slim=1 twice at 2,000 notes (1.4 MB, no-store), once for the
map (graph-canvas-render.js) and once for the dashboard's widgets (dashboard.js). They now share the request in
flight. The map takes a copy, as it rewrites each edge's ends into node objects, and a map render never reuses
an answer that has already landed (it may be older than the change it draws).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _run(steps: str) -> dict:
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        pytest.skip("node is not installed")
    text = (JS / "dashboard.js").read_text(encoding="utf-8")
    m = re.search(r"(?m)^let dashGraphInflight = null;\n.*?\n}\n(?:fetchDashGraph\.[^\n]*\n)*", text, re.S)
    assert m, "dashboard.js has no fetchDashGraph"
    script = f"""
let asked = 0; const waiters = [];
const apiJson = (path) => {{ asked++; return new Promise((r) => waiters.push(() => r({{ edges: [], path }}))); }};
{m.group(0)}
(async () => {{
{steps}
}})().catch((e) => {{ console.error(e); process.exit(1); }});
"""
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_the_map_joins_the_dashboards_read_in_flight() -> None:
    out = _run("""
const a = fetchDashGraph(); const b = fetchDashGraph(true);
waiters.forEach((w) => w()); await Promise.all([a, b]);
console.log(JSON.stringify({ asked, same: a === b }));""")
    assert out == {"asked": 1, "same": True}


def test_a_map_render_never_reuses_a_landed_answer() -> None:
    out = _run("""
const a = fetchDashGraph(); waiters.shift()(); await a; await null;
const b = fetchDashGraph(true); const c = fetchDashGraph();
waiters.forEach((w) => w()); await Promise.all([b, c]);
console.log(JSON.stringify({ asked, fresh: a !== b, joined: b === c }));""")
    assert out == {"asked": 2, "fresh": True, "joined": True}


def test_the_map_reads_through_the_shared_request_and_copies_it() -> None:
    text = (JS / "graph-canvas-render.js").read_text(encoding="utf-8")
    # On the first visit the same shared read was asked for with the press (`tabFirstRead`, navigation-tabs.js).
    assert 'await (endpoint === "/graph?slim=1" ? tabFirstRead.take("graph", () => fetchDashGraph(true)).then(structuredClone) : apiJson(endpoint)).then(graphFill)' in text
