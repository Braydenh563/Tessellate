"""Source text: how the Bookmarks and Contents lists fill a wide window is CSS, which pytest cannot lay out.

The owner, 2026-12-22: "a lot of empty space in some pages". At 2000x1050 thirty bookmarks left 68% of the page bare and
thirty notes in Contents 69%, a name at the left of a 1,770px row. Both now run in columns."""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _wide(selector: str) -> str:
    """The body of `selector` inside a `min-width: 1100px` block, or an empty string."""
    for block in re.findall(r"@media \(min-width: 1100px\) \{\n(.*?)\n\}\n", CSS, re.S):
        hit = re.search(rf"^  {re.escape(selector)} \{{(.*?)\n  \}}", block, re.S | re.M)
        if hit:
            return hit.group(1)
    return ""


def test_bookmark_rows_stand_beside_the_chosen_ones_page():
    """The rows ran across in columns so a name and its menu were not 1,600px apart; since the owner found the page still
    bare (2026-12-22) the list is a column two fifths wide, which keeps that, and the chosen one's page has the rest."""
    body = re.search(r"\n  \.beside:not\(\.is-bare\) \{(.*?)\n  \}", CSS, re.S).group(1)
    assert "grid-template-columns: minmax(0, 2fr) minmax(0, 3fr)" in body
    assert "repeat(auto-fill, minmax(28rem" not in CSS


def test_contents_sections_stand_side_by_side():
    """Whole sections, so Up and Down still walk a section's own rows before the next one's. They were cells of a grid,
    whose rows left the tallest section's height bare beside each short one; now each column fills from the top
    (`renderContents.pack`, tests/test_contents_packed_1222.py)."""
    body = re.search(r"\n\.contents-body > \.contents-outline \{(.*?)\n\}", CSS, re.S).group(1)
    assert "display: grid" in body and "grid-auto-columns: minmax(0, 1fr)" in body
    assert "align-items: start" in body


def test_a_group_head_sticks_under_the_bar():
    """At `top: 0` it stuck behind the bar (101 to 138px, the bar 98 to 144)."""
    top = _wide(".library-view-section .contents-heading")
    assert "top: calc(var(--control-h) +" in top, "measured from the bar, not typed (it stood 6px under it)"
