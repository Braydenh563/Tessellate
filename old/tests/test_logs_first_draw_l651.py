"""Source text: the cost is layout time of rows inside a fetch callback, which only a browser measures (no browser in pytest); the numbers are in the CHANGELOG line.

Logs opens by drawing the newest rows only and adds the rest of its window above in idle chunks
(L-general-651): 200 rows laid out inside the `/logs` response callback were 133 to 291 ms at 4x.
"""

from __future__ import annotations

from pathlib import Path

LOG = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "settings-log.js").read_text(encoding="utf-8")


def test_the_opening_draw_is_the_newest_rows_and_the_rest_comes_in_idle_chunks():
    assert "const LOG_FIRST_ROWS = 50;" in LOG and "const LOG_CHUNK_ROWS = 50;" in LOG
    draw = LOG[LOG.index("function renderLogList"):LOG.index("function widenLogList")]
    assert "logOpening" in draw and "windowRows.slice(windowRows.length - first)" in draw
    widen = LOG[LOG.index("function widenLogList"):]
    widen = widen[: widen.index("\n  }\n") + 5]
    assert "requestIdleCallback" in widen and "insertBefore(fragment, anchor)" in widen
    # A newer draw ends an older widening, so two never insert at once.
    assert "token !== logWidenToken" in widen


def test_the_response_callback_marks_the_next_draw_as_the_opening():
    opening = LOG[LOG.index("async function renderLogs"):]
    opening = opening[: opening.index("startLogStream();")]
    assert opening.index("logOpening = true;") < opening.index("renderActiveLogView();")


def test_a_live_record_appends_to_the_drawn_rows_instead_of_rebuilding_them():
    # L-general-1626: replaceChildren relaid every row per record; at 4x with 200 rows the draw
    # went from a 71 ms median to 8 ms (scratchpad sweep logappend, 30 appends).
    draw = LOG[LOG.index("function renderLogList"):LOG.index("function widenLogList")]
    assert draw.index("appendLogRows(") < draw.index("list.replaceChildren()")
    fast = LOG[LOG.index("function appendLogNodes"):LOG.index("function renderLogList")]
    assert "cur[i] !== nodes[i - dropped]" in fast and "cur[i].remove()" in fast
    assert "replaceWith(earlierLogRow(" in fast
