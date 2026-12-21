"""Source text: a timeline bucket head is pinned until the next one arrives (L-ui-modernisation-1365)."""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR


def _css() -> str:
    return (CSS_DIR / "06-timeline-dialogs.css").read_text(encoding="utf-8")


def test_the_feed_gap_is_inside_the_bucket_the_head_sticks_in():
    """A source check: sticky containment needs a real layout engine; the 42px gap was measured in a browser sweep."""
    css = _css()
    bucket = re.search(r"\.timeline-bucket \{(.*?)\n\}", css, re.S)
    assert bucket and "margin-bottom: calc(var(--space-6) * -1)" in bucket.group(1)
    tail = re.search(r"\.timeline-bucket::after \{(.*?)\}", css, re.S)
    assert tail and "height: var(--space-6)" in tail.group(1)


def test_the_head_has_no_margin_below_it_to_beat_card_h3():
    """A source check: cascade order against card h3 is a layout measurement, taken in a browser sweep."""
    css = _css()
    scoped = re.search(r"\.timeline-feed \.timeline-bucket-head \{(.*?)\}", css, re.S)
    assert scoped and "margin: 0;" in scoped.group(1)
    assert ".timeline-feed .timeline-bucket-head + :is(.timeline-rows, .timeline-bucket-empty)" in css
