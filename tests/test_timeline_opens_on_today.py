"""INBOX 1300 C39: the Timeline opens with Today as its top row and the days
ahead above it, reached by scrolling up. A short feed cannot scroll far
enough on its own, so the missing distance is space under the feed
(the `c39` Playwright sweep (kept out of the repo, which is at its scratchpad file cap) measures Today's row top: 0 on open, after the
Today button and on reopening)."""

from __future__ import annotations

import re
from tests._app_js import frontend_text

JS = frontend_text("timeline.js")


def test_today_is_scrolled_to_the_top_even_in_a_short_feed() -> None:
    body = re.search(r"function timelineScrollToToday\(\) \{(.*?)\n\}\n", JS, re.S)
    #: A day picked lands the same way as Today, so the scroll is one function of both.
    land = re.search(r"function timelineLandOn\(section\) \{(.*?)\n\}\n", JS, re.S)
    assert body and "timelineLandOn(section)" in body.group(1) and land and "paddingBottom" in land.group(1)


def test_it_runs_again_once_the_strip_and_recall_row_have_moved_the_window() -> None:
    late = JS.split("async function renderTimeline(", 1)[1].split("}, TIMELINE_LATE_MS)", 1)[0].split("requestAnimationFrame(", 1)[1]
    assert "timelineScrollToToday()" in late and late.rstrip().count("700") == 1


def test_switching_to_the_feed_view_lands_on_today() -> None:
    """INBOX 1733, second part: opening the Feed from Table or Calendar repainted
    the feed with scrollTop 0, so the seven empty days ahead filled the window
    and Today sat 415 px down (measured at 2000x1250). The view switch and the
    bucket picker land on Today as a fresh read does."""
    # The press handler moved to timeline-scrubber.js as `onTimelineViewPress`, wired by the same click listener.
    scrubber = frontend_text("timeline-scrubber.js")
    assert '$("timeline-view-seg").addEventListener("click", onTimelineViewPress)' in scrubber
    seg = scrubber[scrubber.index("function onTimelineViewPress(") :]
    seg = seg[: seg.index("\n}\n")]
    assert 'mode === "feed"' in seg and "timelineScrollToToday()" in seg
    scale = JS[JS.index('$("timeline-scale").addEventListener("change"') :]
    scale = scale[: scale.index("\n});")]
    assert "timelineScrollToToday()" in scale
