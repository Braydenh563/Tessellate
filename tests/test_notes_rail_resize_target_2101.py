"""Source text: the drawn boxes are measured by scratchpad/ui-sweeps/gaps.js; these pin the rules that place them.

The Notes Connections rail's resize handle is itself a 24px target (L-ui-modernisation-2101).

It measured 11.2px wide (`.sidebar-resize`'s 0.7rem). The four sidebars' handles are 1.5rem boxes
with a 2px line drawn inside; the rail's handle, a grid item placed by notes-rail-spy.js, takes the same."""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import css_text

ROOT = Path(__file__).resolve().parent.parent


def test_the_rail_handle_box_is_the_24px_target_with_a_thin_line():
    rule = re.search(r"\n\.notes-rail-resize \{([^}]*)\}", css_text())
    assert rule, "the rail handle has its own rule after .sidebar-resize"
    assert "width: 1.5rem" in rule.group(1)
    assert "center / 0.14rem 2rem no-repeat" in rule.group(1)  # a 0.14rem line, centred, as long as the other handle's
    assert ".notes-rail-resize::after {\n  content: none;" in css_text()  # no reach-out pseudo that audits read apart


def test_the_handle_starts_at_the_page_cards_edge_and_the_words_start_after_it():
    """Centred on the panel's edge it lay on the last 4px of the notes list, its scrollbar's side (gaps.js, 2026-12-26)."""
    assert 'translate: "-0.5rem 0"' in (ROOT / "frontend/js/page-aside.js").read_text(encoding="utf-8")
    for selector in ("#notes-rail", ".page-aside"):
        rule = re.search(rf"\n{re.escape(selector)} \{{\n  grid-column: 3;([^}}]*)\}}", css_text())
        assert rule and "padding-inline-start: 1rem" in rule.group(1), selector


def test_the_dashboards_quick_row_draws_its_focus_ring_inside():
    rule = re.search(r"\n\.dash-quicklinks button:focus-visible \{([^}]*)\}", css_text())
    assert rule and "outline-offset: -2px" in rule.group(1), "the page's scrollbar covers a ring drawn outside"
