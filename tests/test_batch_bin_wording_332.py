"""The note batch bar names the action as the note menu does (L-ui-modernisation-332)."""

from __future__ import annotations

from tests._app_js import index_html_text


def test_batch_bar_says_move_to_bin() -> None:
    html = index_html_text()
    row = html.split('id="batch-delete"', 1)[1].split("</button>", 1)[0]
    assert "Move to bin" in row and "> Delete" not in row
