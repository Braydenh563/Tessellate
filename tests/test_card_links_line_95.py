"""Source text: the card's layout is a CSS and JS rule and pytest has no layout engine (a sweep measures it).

L-general-1300 (the owner, 2026-12-20) replaced half of L-world-class-95: in
the Notes list's card view the details line is always a row of its own under
the link pills. For 95 the two shared a line when they fitted, and the fit
hung on the details' content width, which changes on hover, so pointing at a
card moved its category and tags up beside the links (measured: links row top
479, details top 480 on one card; now 479 and 514 in both states).
What 95 keeps: two pills before "+N more links".
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._css_paths import css08_text

from tests._app_js import app_js_text

ROOT = Path(__file__).resolve().parent.parent
CSS = css08_text()


def _rule(selector_part: str) -> str:
    for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", CSS):
        if selector.strip().endswith(selector_part):
            return body
    raise AssertionError(f"no rule for {selector_part}")


def test_the_card_never_wraps_as_rows_so_the_details_cannot_share_the_links_line():
    """The intent moved with the owner's report: a card with links is a column like any other."""
    for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", CSS):
        if "#entry-list" in selector and "> li" in selector and ".entry-links" in selector:
            assert "row wrap" not in body, f"{selector.strip()} wraps the card as rows again"
    part = _rule("#entry-list:not(.is-rows) > li:not(.list-window-sentinel) > *")
    assert "flex: 0 0 auto" in part, "every part of the card is a row of its own height"
    assert "--card-part" not in CSS, "the per-card flex token went with the shared line"


def test_the_pills_come_first_and_the_details_after_them():
    links = _rule("li:not(.list-window-sentinel, :has(textarea)) > .entry-links")
    body = _rule("li:not(.list-window-sentinel, :has(textarea)) > .entry-meta")
    assert "order: 1" in links and "order: 2" in body, "the pills come first, the details after them"
    assert "flex:" not in body, "the details take the card's width; no basis that could put them beside the pills"


def test_the_card_view_asks_for_two_pills_and_the_count_replaces_the_rest():
    js = app_js_text()
    # Every card view asks for two (Cards and the gallery, the owner 2026-12-13); Rows asks for none.
    #: A phone shows one and "+n" (L-ui-modernisation-6958).
    assert 'linksShown: notesViewMode !== "rows" ? (matchMedia("(max-width: 599.98px)").matches ? 1 : 2) : 0' in js
    assert "const LINKS_SHOWN = options.linksShown || 3;" in js
    assert "connections.length > LINKS_SHOWN + (options.linksShown ? 0 : 1)" in js
