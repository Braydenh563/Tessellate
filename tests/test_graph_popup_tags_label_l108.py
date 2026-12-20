"""Source text: a visible label is markup and CSS laid out by the browser; it was measured in the running app (numbers below).

L-graph-108: the node popup's tags box had only a placeholder and an
`aria-label`, so once it held text nothing on screen said what it was. It now
has a visible label, on the field's own line so the name costs no height."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_tags_field_has_a_visible_label() -> None:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    label = re.search(r'<label for="graph-popup-tags"[^>]*>([^<]+)</label>', html)
    assert label and label.group(1).strip() == "Tags"
    field = re.search(r'<input id="graph-popup-tags"[^>]*>', html).group(0)
    assert "aria-label" not in field, "the label names it; a second name can drift"


def test_the_label_shares_the_fields_line() -> None:
    css = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    rule = re.search(r"\n\.graph-popup-tags-row \{([^}]*)\}", css).group(1)
    assert "display: flex" in rule and "align-items: center" in rule
