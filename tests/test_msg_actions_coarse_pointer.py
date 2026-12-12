"""Source text: the rule is CSS and a hit test needs a real browser pointer (the 1440 probe is in the commit). L-chat-367: the answer's action row is hit-testable whenever it can be
tapped without a hover first (touch, pen, a hybrid's coarse pointer)."""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend/css/02-chat-graph.css"


def test_actions_shown_for_coarse_pointers():
    css = CSS.read_text()
    m = re.search(
        r"@media \(hover: none\), \(pointer: coarse\) \{\s*\.msg-actions \{([^}]*)\}", css
    )
    assert m, "the always-on rule must cover coarse pointers, not only hover: none"
    assert "opacity: 1" in m.group(1) and "pointer-events: auto" in m.group(1)
    assert "@media (hover: none) {\n  .msg-actions" not in css
