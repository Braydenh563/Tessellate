"""The Notes Connections rail's resize handle is itself a 24px target (L-ui-modernisation-2101).

It measured 11.2px wide (`.sidebar-resize`'s 0.7rem). The four sidebars' handles are 1.5rem boxes
with a 2px line drawn inside; the rail's handle, a grid item placed by notes-rail-spy.js, takes the same."""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import css_text


def test_the_rail_handle_box_is_the_24px_target_with_a_thin_line():
    rule = re.search(r"\n\.notes-rail-resize \{([^}]*)\}", css_text())
    assert rule, "the rail handle has its own rule after .sidebar-resize"
    assert "width: 1.5rem" in rule.group(1)
    assert "center / 0.14rem 2rem no-repeat" in rule.group(1)  # a 0.14rem line, centred, as long as the other handle's
    assert ".notes-rail-resize::after {\n  content: none;" in css_text()  # no reach-out pseudo that audits read apart


def test_the_grip_is_centred_in_the_gutter_not_on_the_rails_edge():
    """Centred on the rail's edge, the 24px box reached 12px into an 8px gutter and covered 4px of the
    card beside it (gaps.js, 1440 rest/tab/notes). Centred in the gutter it overhangs both sides alike."""
    js = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "page-aside.js").read_text(encoding="utf-8")
    assert 'translate: "calc(-50% - var(--space-3) / 2) 0"' in js
