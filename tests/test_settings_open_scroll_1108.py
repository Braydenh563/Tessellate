"""L-general-1108: a Settings open wrote `scroller.scrollTop = 0` on every
pane show, which laid the just-shown window out inside the press (79 ms style
and 17 ms layout at 4x, 2,000 notes, a devtools trace naming settings.js:136).
The reset now runs only when the pane's scroller has moved, as read in its own
scroll event, where layout is clean."""
from __future__ import annotations

import re

from tests._app_js import frontend_text


def _show_section() -> str:
    text = frontend_text("settings.js")
    start = text.index("function showSettingsSection(name, settle = false) {")
    return text[start : text.index("\n}\n", start)]


def test_the_pane_show_resets_the_scroll_only_when_it_has_moved():
    body = _show_section()
    writes = [m.start() for m in re.finditer(r"scroller\.scrollTop = 0", body)]
    assert len(writes) == 1
    assert "if (scroller?._top) {" in body[: writes[0]]


def test_the_scroller_records_where_it_sits_in_its_own_scroll_event():
    text = frontend_text("settings.js")
    start = text.index("function settingsScroller(name) {")
    body = text[start : text.index("\n}\n", start)]
    assert 'el.addEventListener("scroll", () => { el._top = el.scrollTop; }, { passive: true });' in body
