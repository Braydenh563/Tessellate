"""Source text: the rows, hit boxes and dock these pin are geometry only a browser renders.

Four phone findings from a review of the running app (2026-12-22)."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import all_js_text
from tests._css_paths import css_text

ROOT = Path(__file__).resolve().parents[1]


def _rule(css: str, selector: str) -> str:
    bodies = re.findall(r"(?:^|\n|\})\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert bodies, selector
    return "\n".join(bodies)


def test_the_contact_and_chat_rows_stand_at_the_touch_floor():
    """Read from the CSS: a 390px press measured 41.6 and 38px, and no unit test renders."""
    css = css_text()
    assert "min-height: max(var(--row-h), var(--target-min))" in _rule(css, ".contacts-row-open")
    assert "min-height: var(--target-min)" in _rule(css, "#conversation-list .conv-title")


def test_a_citation_marks_own_figure_is_never_under_its_neighbours_hit_box():
    """Read from the CSS: hit testing needs a browser; the stacking order is what fixed it."""
    css = css_text()
    assert "z-index: 1" in _rule(css, ".answer-citation-link::after")
    assert "z-index: 2" in _rule(css, ".answer-citation-link::before")


def test_the_grid_button_leaves_a_phones_document_dock_for_the_menu():
    """Read from the CSS and markup: the width it frees is only measurable in a browser."""
    css = css_text()
    hidden = re.findall(r"#tab-documents \.doc-actions > :is\(([^)]*)\),\s*\n\s*#tab-documents \.doc-view-menu", css)
    assert any("#doc-csv-grid" in selectors for selectors in hidden)
    assert 'data-click-proxy="doc-csv-grid"' in (ROOT / "frontend/surfaces/documents.html").read_text()


def test_a_contact_with_no_fields_offers_the_button_that_adds_one():
    """Read from the script: the sheet is built in the browser only."""
    js = all_js_text()
    assert "Edit adds one" not in js
    assert "contact-field-add" in js
