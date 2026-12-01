"""Source text: a size, clip or fade is measured only in a running browser (the sweeps); this pins the CSS rule that gives it.

A finger reaches every control on a note card (L-ui-modernisation-33).

The trust read measured three at 390x844 under 44px. Measured again with
`elementFromPoint` (the overhang counts): More actions already took 44 through
the shared `::after`; a link pill's menu button took 34, because the facts row
under the links sat 10px below them and its chips' overhangs took the rest;
"+N more links" took 26, with no overhang at all. The fix is the overhang on
"+N more links" and, under a coarse pointer, the facts row kept the overhang's
reach below a card's links, as wrapped link rows already are.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import FORMER_08, sheets

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _text(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_more_links_takes_the_shared_overhang():
    """Source text: a hit area is a stylesheet fact; the phone sweep measures the 44px target in a browser."""
    text = _text("01-forms-settings.css")
    rule = re.search(r"\.chip-interactive::after,([^{]*)\{", text)
    assert rule and ".entry-links-more::after" in rule.group(1)
    more = re.search(r"\.entry-links > button\.ghost\.entry-links-more \{([^}]*)\}", sheets(*FORMER_08))
    assert more and "position: relative" in more.group(1)


def test_the_facts_row_keeps_clear_of_the_links_under_a_finger():
    """Source text: the spacing is a stylesheet fact; the phone sweep measures the gap in a browser."""
    text = sheets(*FORMER_08)
    at = text.index("#entry-list > li:not(.list-window-sentinel):has(> .entry-links) > .entry-meta.note-meta")
    media = text.rfind("@media (pointer: coarse)", 0, at)
    assert media != -1 and "\n}" not in text[media:at]
    rule = text[at : text.index("}", at)]
    assert "calc(var(--target-min) - 1.5rem)" in rule
