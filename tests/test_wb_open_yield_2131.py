"""Source text: the effect needs a browser this suite does not run; measured in the app.

L-whiteboard-2131: a 250-topic map opened in one task, the topics and the
branches together (renderWbObjects 847 ms, wbRenderMapEdges 341 ms at 4x CPU).
While a board is opening, a big map's branches are drawn a task later.
"""

from __future__ import annotations

from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "whiteboard.js").read_text(encoding="utf-8")


def _fn(head: str) -> str:
    start = JS.index(head)
    return JS[start : JS.index("\n}\n", start)]


def test_the_open_asks_for_the_lines_in_a_later_task_and_stops_asking():
    body = _fn("async function openWhiteboardBoard(")
    on = body.index("renderWhiteboard.lines.later = true;")
    off = body.index("renderWhiteboard.lines.later = false;")
    assert on < body.index("await fetchWhiteboardState(") < body.index("renderWhiteboardNow();") < off


def test_only_a_big_map_that_is_opening_waits_and_it_waits_once():
    body = _fn("renderWhiteboard.lines = ")
    assert "if (!lines.later || (wbState.objects || []).length < 100) return lines.draw();" in body
    assert "clearTimeout(lines.timer);" in body and "setTimeout(lines.draw, 0)" in body
    assert "else renderWhiteboard.lines();" in _fn("function renderWhiteboard() {")
