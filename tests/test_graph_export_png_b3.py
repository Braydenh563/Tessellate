"""Audit b3: the saved PNG was fully transparent (corner pixel 0,0,0,0): the page colour was painted
first and `gcDraw` then cleared the canvas. It goes in behind the drawing. The caption's date is
written as the app writes dates (it read "12/22/2026")."""

from tests.test_graph_label_clarity import CANVAS, _function


def test_the_page_colour_is_laid_behind_after_the_map_is_drawn() -> None:
    body = _function(CANVAS, "gcExportPng")
    drawn = body.index("gcDraw(s)")
    assert body.index('"destination-over"') > drawn
    assert body.index("ctx.fillRect(0, 0, out.width, out.height)") > drawn


def test_the_caption_date_is_written_out() -> None:
    assert 'toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })' in _function(CANVAS, "gcExportPng")
