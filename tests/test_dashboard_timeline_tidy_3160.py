"""Source text: layout at given widths is measured by sweep in a browser; these pin the rules that give it.

L-timeline-3160: at 820 the fifth Quick access tile sat alone on a second row, at 390 Recently added was cut
through its sixth row (508px of rows in 456) and the clock look panel covered the tab bar, and an empty
Timeline left Today on its own over the empty card.
"""

from __future__ import annotations

from pathlib import Path

from tests._app_js import frontend_text

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_five_quick_access_tiles_share_one_row_between_the_phone_and_the_wide_grid() -> None:
    css = _css("07-whiteboard-misc.css")
    block = css[css.index("@container quick-access (min-width: 600px)") :][:800]
    assert "has(> :nth-child(5):last-child)" in block and "repeat(5, minmax(0, 1fr))" in block


def test_recently_added_is_not_capped_through_a_row() -> None:
    assert '[data-widget="recent-notes"]) .dash-body {\n  max-height: none;' in _css("07-whiteboard-misc.css")
    assert '.dash-widget[data-widget="recent-notes"] .dash-body,' in _css("01-forms-settings.css")


def test_the_clock_look_sheet_stands_above_the_phone_tab_bar() -> None:
    assert "bottom: calc(var(--status-bar-h) + var(--bottom-tabs-h) + env(safe-area-inset-bottom, 0px));" in _css("dash-hero-lazy.css")


def test_today_is_not_offered_over_an_empty_timeline() -> None:
    assert '$("timeline-jump-today")?.classList.toggle("hidden", nothingLoaded);' in frontend_text("timeline.js")
