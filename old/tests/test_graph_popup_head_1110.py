"""The graph popup's header (owner, 2026-11-10, a screenshot): the title drops a heading's own colon,
the category chip and the filing confidence share one row level with the meta lines, the confidence
says what it is ("95% sure"), and the created date is spelled out, not "03/08/2026"."""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import index_html_text, with_pieces

ROOT = Path(__file__).resolve().parents[1]
JS = with_pieces("graph.js")
HTML = index_html_text()
CSS = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))


def _function(name: str) -> str:
    start = JS.index(f"function {name}(")
    end = JS.find("\nfunction ", start + 9)
    return JS[start : end if end > 0 else None]


def test_the_title_drops_trailing_punctuation():
    head = _function("renderGraphPopupHeader")
    assert re.search(r"\.replace\(/\[\\s:;,\.", head), "a trailing colon or full stop is cut from the title"


def test_an_unsure_filing_asks_and_a_sure_one_says_nothing():
    """The card's rule, not a number of its own (L-general-3201, the owner, 2026-12-22)."""
    head = _function("renderGraphPopupHeader")
    assert 'check.classList.toggle("hidden", !entry.filing_check)' in head
    assert "openFilingCheckMenu(check, entry" in head and "%" not in head


def test_chip_and_check_share_a_row_level_with_the_meta_lines():
    filed = re.search(r'<span class="graph-popup-filed">(.*?)</span></span>', HTML, re.S)
    assert filed and 'id="graph-popup-category"' in filed.group(1) and 'id="graph-popup-check"' in filed.group(1)
    rule = CSS[CSS.index(".graph-popup-ident > .graph-popup-filed {") :][:200]
    assert "grid-area: 2 / 1 / auto / -1" in rule, "from the glyph's column, as the meta lines below"


def test_the_created_date_is_spelled_out():
    info = _function("renderGraphPopupInfo")
    assert "Created ${shortDate(entry.created_at)}" in info and "toLocaleDateString()" not in info
