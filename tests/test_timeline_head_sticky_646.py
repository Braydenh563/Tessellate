"""Source text: L-ui-modernisation-646, the sweep's "head stays pinned" check.

Cause (measured at 1024, 1440 and 390): a day ahead with nothing in it is a section holding only its head and
the calendar's Add (timeline.js, `data-empty`), so there is nothing for its head to stick over: it scrolls away
like any block. The sweep scrolled a fixed 260px from wherever the feed already was, which at 1024 landed in the
run of empty future days (head 42px down) and at the other widths in a populated day. The check has to measure
a populated bucket, chosen by content, never by the scroll offset a width happened to leave."""
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_empty_day_ahead_is_a_head_with_no_rows():
    js = frontend_text("timeline.js")
    assert 'section.dataset.empty = "1"' in js
    assert "A day ahead with nothing in it is its head and the calendar's Add." in js


def test_bucket_head_is_sticky_to_the_scroll_box_top():
    """Source text: sticky is a layout fact that only a browser shows; the sweep measured the 0px gap (L-ui-modernisation-646)."""
    css = (ROOT / "frontend/css/06-timeline-dialogs.css").read_text()
    head = css.split("\n.timeline-bucket-head {", 1)[1].split("}", 1)[0]
    assert "position: sticky;" in head and "top: 0;" in head


def test_sweep_measures_a_populated_bucket():
    """Source text: the sweep is a browser script the suite does not run, so its choice of bucket is pinned by reading it."""
    sweep = (ROOT / "scratchpad/ui-sweeps/timeline.js").read_text()
    check = sweep.split("Sticky, measured", 1)[1].split("Arrows walk the rows", 1)[0]
    assert "box.scrollTop = before + 260" not in check
    assert "section[data-bucket]:not([data-empty])" in check
