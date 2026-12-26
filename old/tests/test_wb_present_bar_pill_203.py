"""Source text: the radius and padding are measured in the browser (999px, 4px 6.4px, same as the tools row); this pins the rule.

L-whiteboard-203: the history and present bars are pills.
"""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "library-lazy.css").read_text()


def test_present_and_history_bars_are_pills_with_a_narrow_fallback():
    rule = ".whiteboard-floating-panel.whiteboard-floating-panel.wb-present-bar {"
    at = CSS.index(rule)
    body = CSS[at : CSS.index("}", at)]
    assert "border-radius: var(--radius-pill)" in body and "padding: var(--space-1) var(--space-2)" in body
    assert "wb-present-bar > button {\n  border-radius: var(--radius-in-pill)" in CSS
    assert "@media (max-width: 599.98px) {\n  .whiteboard-floating-panel.whiteboard-floating-panel.wb-present-bar" in CSS
