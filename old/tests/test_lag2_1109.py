"""INBOX 1716, the owner's lag lines for the OCR viewer and the perch look (static: no browser in pytest).

Measured with a 4x CDP CPU throttle on 320 notes and a stored 60-section page (the numbers are in the
CHANGELOG line): the regions answer's continuation paid 45 to 91ms of forced layout for a scroll of
the reading list, and the dock fit measured three times where one fits a wide row.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _body(src: str, head: str) -> str:
    start = src.index(head)
    return src[start : src.index("\n}\n", start) + 2]


def test_the_reading_list_scrolls_in_the_next_frame_not_in_the_answer() -> None:
    src = frontend_text("library.js")
    reveal = _body(src, "function ocrRevealRegionsForPage(")
    assert "scrollIntoView" not in reveal, "a scroll right after the list was rebuilt lays the dialog out in the script"
    # Or the heading of that page, which stands over its first section.
    assert re.search(r"ocrUi\.revealPending = .*\bfirst;", reveal)
    schedule = _body(src, "function ocrScheduleFitDock(")
    assert "scrollIntoView" in schedule and "ocrUi.revealPending = null;" in schedule


def test_a_wide_dock_is_measured_once() -> None:
    fit = _body(frontend_text("library.js"), "function ocrFitDock(")
    # The width is the ResizeObserver's (test_lag_owner_log_1122), so no `.width` read.
    assert "width >= 720 && fits(0)" in fit


def test_the_perch_look_does_not_repeat_on_an_unchanged_page() -> None:
    look = _body(frontend_text("avatars.js"), "function nameMarkBuddyCheck(")
    assert "nmb.lastClear" in look
    # L-general-671: the stamp is the content one; an editor's own keys write the page but move no control.
    assert "nmb.contentAt <= clear.at && nmbFollow.scrollAt <= clear.at" in look
