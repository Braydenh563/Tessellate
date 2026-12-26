"""The Reminders row's date and its ⋯ never share pixels, and the ⋯ takes a
plain click (the owner, 2026-10-27: both right edges measured 1230 and a plain
Playwright click was intercepted until the row was hovered).

Measured by `scratchpad/ui-sweeps/remkebab.js` at 1280: date 1045..1230 and
kebab 1202..1230 with the element at the kebab's centre the date, before; date
1010..1195, kebab 1202..1230 (a 6px gap) and the kebab the hit, after.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_ROWS = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_the_time_and_the_kebab_are_columns_of_one_grid() -> None:
    """The time left the row's right end for the line of facts under the words (2026-12-22), so it cannot reach
    the ⋯: the words and their facts are one column, the actions the next, a gap token between."""
    js = (ROOT / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    row = js[js.index("function reminderItem(") : js.index("function reminderTarget(")]
    assert "main.append(" in row and "entry-date" in row and "row.append(date" not in row
    grid = _rule(CSS_ROWS, "#reminder-groups .entry-meta")
    # The column is still the buttons' own width; capped, so at 200% text they wrap and never cover the words.
    assert "grid-template-columns: auto minmax(0, 1fr) fit-content(55%);" in grid and "gap: 0 var(--space-3);" in grid


def test_on_hover_the_time_stays_and_nothing_lies_over_it() -> None:
    """wrapzoom sweep, every width: the 222px strip lay over the 250px time, so 29px of "Wed," showed beside
    "+1h". The time then left on hover; now it stays, because the strip has its own column."""
    assert ".entry-date {\n  display: none" not in CSS_ROWS
    assert "position: absolute" not in _rule(CSS_ROWS, "#reminder-groups .entry-actions")


def test_the_kebab_takes_presses_at_rest_and_only_the_other_actions_wait_for_hover() -> None:
    strip = _rule(CSS_ROWS, "#reminder-groups .entry-actions")
    assert "opacity: 1;" in strip and "pointer-events" not in strip and "background" not in strip
    #: The buttons wait by the shared `.row-quick` (DESIGN.md, "At rest", 2026-12-26: Edit with them), never the kebab's `.menu-wrap`.
    js = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")
    assert js.count('classList.add("row-quick")') == 1
    assert "#tab-reminders .entry-actions {\n  opacity: 0" not in CSS_ROWS
