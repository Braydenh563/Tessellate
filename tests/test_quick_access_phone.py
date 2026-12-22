"""At a phone's width every Quick access action is whole on screen.

libr-1011 made two tiles fit where the second sat past the viewport (105 of its
240px showing). Intent moved 2026-12-22 (design pass): the sideways strip still
hid Remind me and New meeting, so the actions are one grid, icon over label,
and nothing is off screen."""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend/css/07-whiteboard-misc.css").read_text(encoding="utf-8")
ROW = "#dash-quicklinks .launch-row-start:not(.quick-edit-row)"


def _phone(selector: str) -> str:
    rule = re.search(r"(?m)^  " + re.escape(selector) + r" \{([^}]*)\}", CSS)
    assert rule, selector
    return rule.group(1)


def test_a_phone_draws_the_actions_as_a_grid_that_fits():
    row = _phone(ROW)
    assert "display: grid" in row
    floor = re.search(r"repeat\(auto-fit, minmax\(([\d.]+)rem, 1fr\)\)", row)
    assert floor, row
    # Five tiles and four 6.4px gaps inside a 360px phone's 334px column.
    assert float(floor.group(1)) * 16 * 5 + 4 * 6.4 <= 334
    assert "repeat(4, minmax(0, 1fr))" in _phone(ROW + ":has(> :nth-child(6))")


def test_no_phone_rule_scrolls_the_actions_sideways():
    assert not re.search(r"\.launch-row-start > \* \{\s*flex: 0 0 min\(", CSS)
