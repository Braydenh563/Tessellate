"""Source text: a panel's box is markup nesting plus the absence of a css rule; the pixels were measured
with Playwright at 1440, 1000 and 390 (same card edges and dock place as Documents, 24 items inside). The Library's All view draws its dock and its items in one panel, as
every other sub-tab does (L-ui-modernisation-543).

Measured before, light, at 1440, 1000 and 390 wide: Documents, Boards, Images, Files, Recordings, Skills, Bookmarks
and Contents each hold their dock and their list in one `.card.glass` (12.8px padding, 1px border, 8px radius). All
alone had none: its card closed after the filters, so the items sat outside it, and the card itself was
`display: contents` from 600px and stripped of its box under 1100px, leaving the dock bare at x 8 and the items on
the page's ground. The dock still sticks: a sticky bar inside the card that also holds the list is the shape the
other seven docks already stick in (tests/test_library_sticky_dock_1213.py).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _all_card() -> str:
    start = INDEX.index('<section class="card library-controls glass">')
    return INDEX[start : INDEX.index("</section>", start)]


def test_the_all_views_card_holds_its_dock_and_its_items():
    card = _all_card()
    for part in ('data-dock-name="library"', 'id="library-selectbar"', 'id="library-grid"', 'id="library-pagination"', 'id="library-empty"'):
        assert part in card, part


def test_the_all_views_card_keeps_its_box_at_every_width():
    assert not re.search(r"#library-view-documents > \.library-controls\s*\{\s*display: contents", CSS)
    for block in re.findall(r"#tab-library \.library-controls\s*\{[^}]*\}", CSS):
        for gone in ("border: 0", "background: none", "padding-inline: 0"):
            assert gone not in block, gone
