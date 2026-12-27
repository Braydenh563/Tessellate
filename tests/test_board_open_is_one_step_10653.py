"""Source text: history needs a browser, so the wiring is what a test can see (L-general-10653): a board opened from
another page records one step, not the list it is drawn over as well."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_way_to_a_board_from_another_page_records_no_step_of_its_own() -> None:
    js = frontend_text("whiteboard.js").split("async function openWhiteboardBoard", 1)[1][:2600]
    assert 'if (document.body.dataset.tab !== "library") tabHistory.navigating = true;' in js
    assert "tabHistory.navigating = walking;" in js
