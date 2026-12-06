"""Source text: the frontend has no JS runner here, and the timing is covered live by perchall.js.

A perched companion looks again when content is added under it, and when a walk dropped the look.

`perchall.js` "content grew": a list filled a scrolling section, so no size changed and no size observer fired; a card
title slid under the figure on the status bar and was found only on the next beat. The views observer now queues a
throttled look for child changes, and the look dropped while the figure walks is asked again on a timer.
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_child_changes_in_a_tab_queue_a_look():
    src = (JS / "avatars-views.js").read_text()
    assert "function nameMarkBuddyContentLook" in src
    assert 'r.type === "childList"' in src and "nameMarkBuddyContentLook();" in src
    assert "nmbContentLookAt + 300" in src, "the look must be throttled"


def test_a_look_dropped_on_a_walk_is_asked_again():
    src = (JS / "avatars-place.js").read_text()
    body = src[src.index("function nameMarkBuddyCheck()"):]
    # L-general-113: a poof under way is a walk here too (the look read the face mid-poof and restarted the move).
    walk = body.index('contains("nmb-walking")) && !nmb.pinned')
    assert 'classList.contains("nmb-poofing") || ' in body[walk - 60:walk]
    assert "setTimeout(queueNameMarkBuddyCheck, 300)" in body[walk:walk + 400]
    assert walk < body.index("nmb.pinned || nmb.away"), "the walk branch must come before the dropping gate"


def test_a_face_scan_is_not_repeated_over_a_page_being_written():
    """L-ui-modernisation-367: three scans in the half second after a Library press laid out a page still being drawn."""
    src = (JS / "avatars-place.js").read_text()
    body = src[src.index("function nameMarkBuddyCheck()"):]
    gate = body.index("nmb.faceScan === scanned")
    assert "performance.now() - nmb.pageAt < 100" in body[gate:gate + 120]
    assert "setTimeout(queueNameMarkBuddyCheck, 150)" in body[gate:gate + 300]
    assert gate < body.index("nameMarkBuddyFaceControls(buddy, cut)"), "before the read"
    assert 'nmb.faceScan = under.length ? "" : scanned' in body, "only an empty answer stands in for the next look"


def test_the_row_window_retune_reads_after_the_frame_that_draws_the_rows():
    src = (JS / "row-window.js").read_text()
    assert "afterFrames(() => { if (!off) rowWindowRetune(" in src
