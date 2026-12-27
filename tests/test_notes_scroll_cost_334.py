"""Source text: a scroll's layout cost is a timing, which a unit test cannot assert; the live 4x CPU measure is in the commit (L-ui-modernisation-334, L-general-163)."""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def _body(src: str, head: str) -> str:
    start = src.index(head)
    return src[start : start + 3000]


def test_spacing_cache_ignores_the_scrolling_flag():
    # `data-scrolling` is set on <html> by every scroll gesture; an unfiltered
    # observer emptied the cache then, so each gesture paid a probe layout.
    js = app_js_text()
    m = re.search(r"new MutationObserver\(\(\) => spacingPxCache\.clear\(\)\)\.observe\(document\.documentElement, (\{[^}]*\})", js)
    assert m, "spacing cache observer not found"
    assert "attributeFilter" in m.group(1)
    assert "data-scrolling" not in m.group(1)


def test_meta_fit_waits_once_per_draw():
    # The deferred fit ran on every redraw of a row for good; it must unhook
    # itself and be re-armed only when a fit finds the row off screen again.
    js = app_js_text()
    body = _body(js, "function fitNoteMetas(metas)")
    assert "removeEventListener(\"contentvisibilityautostatechange\"" in body


def test_menu_close_on_scroll_is_one_per_frame():
    js = app_js_text()
    assert re.search(r"function closeActionMenusOnScroll\(event\) \{\s*menuScrollTarget = event\.target;", js)
    # afterFrames (prefs.js) is requestAnimationFrame; the wake-source refactor moved the call onto it. Intent unchanged: one per frame.
    assert re.search(r"requestAnimationFrame|afterFrames\(", _body(js, "function closeActionMenusOnScroll(event)"))


def test_meta_fit_observer_reads_nothing_and_skips_a_width_it_has_fitted():
    # The row window builds rows as a list scrolls; each callback's `checkVisibility` then paid a
    # whole style pass (476 ms in ten wheel steps at 4x CPU). The observer's box says the same.
    js = app_js_text()
    body = js[js.index("const noteMetaFit = new ResizeObserver(") :][:500]
    assert "checkVisibility" not in body and "getBoundingClientRect" not in body
    assert "noteMetaFitWidth.get(target) === width" in body
    assert "afterFrames(() => setTimeout(fitNoteMetasDue), 1)" in body


def test_rail_room_check_takes_the_observed_box():
    # The list grows as rows are built; a read there paid a style pass per scroll step (199 to 283 ms).
    js = app_js_text()
    body = js[js.index("renderNotesRail.ro = new ResizeObserver(") :][:900]
    assert "getBoundingClientRect" not in body
    assert "borderBoxSize?.[0]?.inlineSize" in body


def test_the_notes_rows_a_scroll_reaches_land_a_batch_at_a_time():
    # L-general-10950: a card a frame repainted the page in every frame: 18 to 24 ms of the page's own thread a frame at
    # 4x CPU, 10 to 11 in batches. What a batch does is run in tests/test_window_rows.py; here, that Notes asks for one
    # and that it fits inside the margin rows are built ahead by, at the 132px a card is guessed at.
    js = app_js_text()
    batch = int(re.search(r"const NOTE_WINDOW = \{[^}]*\bbatch: (\d+)", js).group(1))
    assert "batch: NOTE_WINDOW.batch," in _body(js, "function renderWindowed(")
    assert batch >= 3 and batch * 132 < int(re.search(r"const ROW_WINDOW_MARGIN_PX = (\d+);", js).group(1))


def test_cards_drawn_by_a_scroll_share_one_read_of_their_filing_choices():
    # One request a frame while uncategorised cards came in (45 in 50 notches): now at most one each quarter second.
    js = app_js_text()
    assert "Math.max(0, filingChoiceChips.again - performance.now())" in js
    assert "filingChoiceChips.again = performance.now() + 250;" in js
