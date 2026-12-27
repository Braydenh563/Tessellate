"""Source text: a clamp and history calls only a browser can show (both measured there).

What the blind test of "Also about <name>" tripped on (2026-12-26)."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import app_js_text


def test_a_row_is_not_cut_to_one_line_and_says_no_empty_category():
    """Source text: a clamp and a filter; the widths are measured in the running app."""
    assert "-webkit-line-clamp: 3" in (Path(__file__).parents[1] / "frontend/css/connections-lazy.css").read_text(encoding="utf-8").split(".connection-row-title {", 1)[1].split("}", 1)[0]
    assert 'named === "Uncategorised"' in app_js_text()


def test_a_link_followed_between_notes_is_a_step_back_returns_from():
    """Source text: history lives in the browser; measured there, see the CHANGELOG line."""
    text = app_js_text()
    assert "refine: at === path[0]" in text
    assert "flashEntry)(link.id, { from: data.subjectId })" in text
