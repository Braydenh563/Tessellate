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
