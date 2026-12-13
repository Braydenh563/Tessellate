"""Source text: the data step's chunking needs a browser's task queue, which this suite does not run; the
numbers measured at 4x CPU on 2,000 notes are in the commit body (L-graph-80).

After the /graph read, the whole render ran as one task of 230 to 330 ms at 4x CPU on 2,000 notes:
the legend, the filters, the node and line copies, the indexes, the worker's start, the stats, the
minimap's first wiring (about 40 ms) and a JSON text of the whole read for the visit key, with
150 to 230 ms of garbage collection inside it. The render now yields to the browser between its phases,
each phase checking that it is still the newest render, and leaves the minimap and the visit key to
an idle moment after the first frame.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
RENDER = (JS / "graph-canvas-render.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    at = RENDER.index(f"function {name}(")
    return RENDER[at : RENDER.index("\n  }\n", at)]


def test_the_data_step_yields_between_its_phases() -> None:
    body = _body("renderGraphCanvas")
    parts = body.split("await gcYield();")
    assert len(parts) >= 4, "the data step is at least four tasks"
    for part in parts[1:]:
        assert part.lstrip().startswith("if (sequence !== s.renderSeq) return;"), part[:80]


def test_a_yield_gives_way_to_the_browser() -> None:
    yielding = _body("gcYield")
    assert "scheduler.yield()" in yielding and "setTimeout(resolve, 0)" in yielding


def test_the_minimap_and_the_visit_key_wait_for_an_idle_moment() -> None:
    body = _body("renderGraphCanvas")
    assert "initGraphMinimap();" not in body and "graphMinimapPaint();" not in body
    assert "const visitKey = gcVisitKey(s, data);" not in body
    later = _body("gcAfterFirstFrame")
    assert "requestIdleCallback" in later
    assert "initGraphMinimap();" in later and "graphMinimapPaint();" in later
    assert "s.visitKey = gcVisitKey(s, data)" in later and "requestIdleCallback(fn" in later
    assert "sequence !== s.renderSeq" in later


def test_a_return_visit_still_reads_its_key_before_it_decides() -> None:
    """The keep (L-general-505) compares this read's key with the last one's: it is read at once only then."""
    body = _body("renderGraphCanvas")
    assert "visit && s.visitKey ? gcVisitKey(s, data) : null" in body
    assert "if (visit && gcVisitHolds(s, visitKey)) return gcKeepVisit(s, reframe);" in body
    #: No key read yet (`null`, until the idle moment) never matches a key not read.
    assert "return Boolean(key && s.visitKey === key" in _body("gcVisitHolds")
