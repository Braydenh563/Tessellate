"""Library board and map cards keep their structure when a stored thumbnail
replaces the SVG preview (INBOX 1331, a regression from INBOX 1317)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "css"


def _rule(text: str, selector: str) -> str:
    # Every rule whose selector list holds `selector`, joined: a list is one rule per part.
    found = re.findall(r"(?:^|[,}\n])\s*" + re.escape(selector) + r"(?:\s*,[^{}]*)?\s*\{([^}]*)\}", text)
    assert found, f"no rule for {selector}"
    return "\n".join(found)


def test_card_children_are_header_title_picture_footer_in_order():
    js = (ROOT / "frontend" / "js" / "boards-gallery.js").read_text(encoding="utf-8")
    assert "card.append(top, title, minimap, meta);" in js


def test_picture_spans_the_grid_whatever_element_it_is():
    css = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    # One selector per part since L-ui-modernisation-466 (each is filed under its class).
    base = ".library-grid:not(.library-list) .library-board-card > "
    assert "grid-column: 1 / -1" in _rule(css, base + ".board-minimap")
    assert "grid-column: 1 / -1" in _rule(css, base + ".library-card-meta")
    # The old `svg`-only selector let the <img> into the title's track.
    assert ":is(svg, .library-card-meta)" not in css


def test_title_truncates_and_footer_is_one_line():
    css = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    base = ".library-grid:not(.library-list) .library-board-card > "
    title = _rule(css, base + ".library-card-title")
    for need in ("text-overflow: ellipsis", "white-space: nowrap", "min-width: 0"):
        assert need in title
    assert "white-space: nowrap" in _rule(css, base + ".library-card-meta")
    assert "flex: 0 0 auto" in _rule(css, base + ".library-card-meta > .library-card-when")


def test_the_whole_board_is_in_its_thumbnail():
    """The owner, 2026-12-23 ("the thumbnails are broken"): `cover` cut the first topic off a tall map."""
    css = (CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = _rule(css, "img.board-minimap")
    assert "object-fit: contain" in rule and "background" not in rule


def test_a_phone_row_has_no_picture_so_the_title_has_the_line():
    """L-general-1301: at 360 the 72px picture and the 44px tick left the title 69px of a 307px row.

    Source text, because pytest has no layout engine; the probe measured 69px to 154px.
    """
    lib = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    block = lib[lib.index("/* A phone, and a window zoomed to twice its size: the title over one line of facts"):]
    block = block[block.index("@media (max-width: 819.98px)"):]
    assert re.search(r"\.library-list \.library-card-thumb,\s*\.library-list \.board-minimap \{\s*display: none;", block)
