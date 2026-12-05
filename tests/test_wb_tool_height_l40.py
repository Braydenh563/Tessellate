"""L-ui-modernisation-282: the whiteboard's round tools read `--control-h-body`
(36px at the root size) instead of a 36px literal. The 1.5rem hit square has no
token: the token budget (tests/test_style_scale.py, 417) is full and a new one
needs a retired one (see INBOX).

Reads source text because a token in a stylesheet is a CSS fact; the computed size needs a browser and the text pins the declaration a sweep measured.
"""

from __future__ import annotations

from tests._css_paths import CSS_DIR


def test_the_round_tools_read_the_body_height():
    text = (CSS_DIR / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    start = text.index(".wb-tool-group button {")
    rule = text[start : text.index("}", start)]
    assert "width: var(--control-h-body);" in rule and "height: var(--control-h-body);" in rule
