"""One edge path for every stroked edge (the owner, 2026-12-13: "trace or similarity links dont
follow the link types if they are organic or curved"): the base pass, the hover line, a trace
route, its hit test and the leaving lines all add their segment through `gcEdgePath`."""

from __future__ import annotations

import json
import subprocess

from tests._js_scope import canvas_text

GRAPH = canvas_text()


def _body(signature: str) -> str:
    start = GRAPH.index(signature)
    return GRAPH[start : GRAPH.index("\n}\n", start) + 2]


def _run(a, b, curved, trim=False):
    bow = _body("function gcBowPoint(")
    edge = _body("function gcEdgePath(")
    trim_js = "(n, t) => ({ x: n.x + 1, y: n.y })" if trim else "null"
    script = f"""
{bow}
{edge}
const calls = [];
const path = {{ moveTo: (x, y) => calls.push(["M", x, y]), lineTo: (x, y) => calls.push(["L", x, y]),
  quadraticCurveTo: (cx, cy, x, y) => calls.push(["Q", cx, cy, x, y]) }};
const ret = gcEdgePath(path, {json.dumps(a)}, {json.dumps(b)}, {json.dumps(curved)}, null, {trim_js});
console.log(JSON.stringify({{ calls, ret, bow: gcBowPoint({json.dumps(a)}, {json.dumps(b)}) }}));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


A = {"id": "a", "x": 0, "y": 0}
B = {"id": "b", "x": 100, "y": 0}


def test_straight_is_a_line():
    out = _run(A, B, False)
    assert out["calls"] == [["M", 0, 0], ["L", 100, 0]] and out["ret"] is None


def test_curved_bows_exactly_where_the_base_pass_does():
    out = _run(A, B, True)
    bow = out["bow"]
    assert bow["y"] != 0, "gcBowPoint must bow the link"
    assert out["calls"] == [["M", 0, 0], ["Q", bow["x"], bow["y"], 100, 0]]


def test_trim_pulls_each_end_in_along_the_curve():
    out = _run(A, B, True, trim=True)
    assert out["calls"][0] == ["M", 1, 0] and out["calls"][1][-2:] == [101, 0]


def test_every_edge_stroker_goes_through_the_shared_helper():
    for name in ("function gcDrawEdgeHover(", "function gcDrawTrace(", "function gcMarkLeaving("):
        body = _body(name)
        assert "gcEdgePath(" in body, name
    for name in ("function gcDrawEdgeHover(", "function gcDrawTrace(", "function gcMarkLeaving("):
        body = _body(name)
        assert "ctx.lineTo(to.x, to.y)" not in body and "lines.lineTo(" not in body, name
    assert "gcEdgePath(bucket.path, a, b, curvedLinks" in GRAPH


def test_trace_follows_the_active_link_style_in_its_head_and_hit_test():
    trace = _body("function gcDrawTrace(")
    assert "gcCurvedLinks(s)" in trace and "gcQuadAt(from, gcBowPoint(from, to), to, 0.5)" in trace
    hit = _body("function gcTraceRouteAt(")
    assert "gcCurvedLinks(s)" in hit and "gcBowPoint(a, b)" in hit
