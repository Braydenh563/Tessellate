"""Source text: :focus-visible matching after a click and a keypress needs a browser; the rule that removes the page ring is read here.

A tab page never draws the global keyboard ring round itself (L-ui-modernisation-392).

`.tab-page` is tabindex -1: a click on blank space focuses it, and the next key press
makes `:focus-visible` match, so the 2px accent outline wrapped the whole page, clipped
at the sidebar and the viewport. Measured at 1440 dark: outline 2px rgb(120, 168, 255)
on #tab-notes after a blank click plus Shift.
"""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css" / "02-chat-graph.css"


def test_tab_page_focus_visible_has_no_outline():
    text = CSS.read_text(encoding="utf-8")
    m = re.search(r"\.tab-page:focus-visible\s*\{([^}]*)\}", text)
    assert m, "the tab page needs its own :focus-visible rule"
    assert re.search(r"outline:\s*none", m.group(1))
    assert "!important" not in m.group(1)
