"""Source text: how many tiles fit a row is the browser's layout, and this suite has no browser.

No Quick access tile stands alone under the others, and a Dashboard list ends at a whole row (L-timeline-3160).

Measured at 820 with the five starting tiles: four and one, New meeting alone.
Recently added's body was 456px of 508 below 820, cut through a line."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
FORMS = (ROOT / "frontend/css/01-forms-settings.css").read_text(encoding="utf-8")
ROW = '  #tab-dashboard:not([data-density="compact"]) .launch-row-start:not(.quick-edit-row)'
WIDE = "  #dash-quicklinks .launch-row-start:not(.quick-edit-row):has(> :nth-child({}))"


def _media(query: str, holding: str) -> str:
    for block in re.finditer(r"@media " + re.escape(query) + r" \{\n(.*?)\n\}", CSS, re.S):
        if holding + " {" in block.group(1):
            return block.group(1)
    raise AssertionError(f"no {holding.strip()} under {query}")


def _rule(block: str, selector: str) -> str:
    return block.split(selector + " {", 1)[1].split("}", 1)[0]


def test_a_tablet_holds_the_five_tiles_in_one_row():
    block = _media("(min-width: 600px) and (max-width: 1099.98px)", ROW)
    floor = re.search(r"repeat\(auto-fit, minmax\(([\d.]+)rem, 1fr\)\)", _rule(block, ROW))
    assert floor
    # Five tiles and four 6.4px gaps inside a 600px window's 584px column.
    assert float(floor.group(1)) * 16 * 5 + 4 * 6.4 <= 584
    assert "repeat(4, minmax(0, 1fr))" in _rule(block, ROW + ":has(> :nth-child(6))")


def test_a_wide_window_knows_how_many_tiles_it_has():
    block = _media("(min-width: 1100px)", WIDE.format(6))
    for tiles in (6, 7, 8):
        rule = _rule(block, WIDE.format(tiles))
        assert "/ 4" in rule
        assert f"({tiles} * 11rem + {tiles - 1} * var(--space-6) - 100%) * 999" in rule
    source = (ROOT / "frontend/js/dashboard.js").read_text(encoding="utf-8")
    assert "const QUICK_ACCESS_MAX = 8;" in source, "a ninth tile needs its own count in the stylesheet"


@pytest.mark.parametrize("widget", ["recent-notes", "most-opened", "most-linked"])
def test_a_list_of_a_fixed_few_notes_is_not_cut(widget):
    name = f'[data-widget="{widget}"]'
    natural = re.search(r'((?:\.dash-widget\[data-widget="[a-z-]+"\] \.dash-body,?\s*)+)\{([^}]*)\}', FORMS)
    assert natural and name in natural.group(1) and "overflow: visible" in natural.group(2)
    uncapped = re.search(r"((?:\.dash-widget:is\([^)]*\) \.dash-body,?\s*)+)\{\s*max-height: none;", CSS)
    assert uncapped and name in uncapped.group(1)
