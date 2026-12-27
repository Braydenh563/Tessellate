"""Source text: the drawn names need a canvas; the measured numbers are in the CHANGELOG, this pins the wiring (L-graph-99)."""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_a_treemap_name_is_seated_inside_its_group():
    more = _text("graph-canvas-frame-more.js")
    assert "GC.gcTreemapSeat(s, node, size, padX)" in more and "if (seat === false) continue;" in more
    frame = _text("graph-canvas-frame.js")
    body = frame.split("function gcTreemapSeat(", 1)[1].split("\n  }\n", 1)[0]
    #: Its column's edge, or the box's where it has none; the seat is always right of the dot since 2026-12-26.
    assert "Math.min(group.x1, node.cell?.right ?? group.x1)" in body and "return false" in body
