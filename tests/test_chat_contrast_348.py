"""Source text: the rule is a CSS or wiring fact the sweep measured.

Chat ink that read under 4.5:1 (L-ui-modernisation-348): the faded unavailable controls and the user label."""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(text: str, selector: str) -> str:
    start = text.index(selector)
    return text[start : text.index("}", start)]


def test_an_unavailable_control_keeps_full_strength_ink_and_says_so_with_its_edge() -> None:
    """An unavailable control keeps full strength ink and says so with its edge: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    rule = _rule((CSS / "05-sidebars-themes.css").read_text(encoding="utf-8"), "button.ai-unavailable,")
    assert "opacity: 1;" in rule and "color: var(--muted);" in rule and "dashed" in rule


def test_the_user_label_is_not_white_ink_on_the_accent_tint() -> None:
    """The user label is not white ink on the accent tint: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = (CSS / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    rule = _rule(text, ".msg.user .msg-role {\n  color")
    assert "on-accent" not in rule and re.search(r"opacity:\s*1;", rule)
