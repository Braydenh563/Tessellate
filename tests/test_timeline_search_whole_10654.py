"""Source text: paging needs a browser, so the wiring is what a test can see (L-general-10654): a Timeline search
reads every page of the range before it says what it found (a notebook of 2,700 showed 86 of 113 matches)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_timeline_search_loads_the_rest_of_the_range() -> None:
    js = frontend_text("timeline-scrubber.js").split('$("timeline-search").addEventListener("input", debounced(async', 1)[1][:700]
    assert "timelineNextCursor" in js and "await timelineLoadMore(" in js
