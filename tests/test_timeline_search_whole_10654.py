"""Source text: a search needs a browser, so the wiring is what a test can see (L-general-10654): a Timeline search is
over the whole range, not the pages scrolled to so far (a notebook of 2,700 showed 86 of 113 matches)."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_timeline_search_asks_for_the_whole_range() -> None:
    """Its intent moved (L-timeline-10650, 2026-12-27): it paged in every row and read their titles here; the server now
    reads the words over the range and says how many, so the search is a load (tests/test_same_words_same_things_10653.py
    holds the route to it)."""
    js = frontend_text("timeline-scrubber.js")
    assert '$("timeline-search").addEventListener("input", debounced(() => timelineSearch()));' in js
    assert "await renderTimeline();" in js.split("async function timelineSearch(", 1)[1][:1200]


def test_a_timeline_search_is_read_from_its_first_match() -> None:
    js = frontend_text("timeline-scrubber.js").split("async function timelineSearch(", 1)[1][:1700]
    assert 'text ? ($("timeline-scroll").scrollTop = 0) : timelineScrollToToday();' in js
