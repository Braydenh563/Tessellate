"""Source text: the cascade outcome for the button is a CSS fact, and pytest has no browser to compute it.

Generate from path is the filled button recipe (owner bug H).

Reads source text because the cascade outcome is a CSS fact.

Reported as reading disabled: a grey outline, low-contrast text, icon and
chevron crammed against the label. Measured in the running app on a traced
route: the summary drew as the tonal ghost because the generic
`summary:not(.icon-only):not(.icon-button)` rules (07-whiteboard-misc.css,
specificity (0,3,1)) outranked `.story-mode-btn`'s own colours, so the filled
face written for it never showed. It is the trace card's one action, so it is
the filled recipe (DESIGN.md, Buttons: the ramp): `--on-accent` over
`--accent-surface`, 7.69:1 light and 8.01:1 dark (4.5 wanted), 6.4px
(`--space-2`) between icon, label and chevron. The generic rules now weigh no more than `summary`.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"
#: The trace card's rules load with the graph, out of the boot CSS.
DOCK = (CSS / "graph-lazy.css").read_text(encoding="utf-8")
MISC = (CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8")


def _body(source: str, selector: str) -> str:
    match = re.search(r"\n" + re.escape(selector) + r" \{([^}]*)\}", source)
    assert match, selector
    return match.group(1)


def test_the_opener_is_the_filled_recipe():
    body = _body(DOCK, ".story-mode-btn")
    assert "--button-ground: var(--accent-surface)" in body and "background: var(--button-ground)" in body
    assert "color: var(--on-accent)" in body
    assert "gap: var(--space-2)" in body
    assert "ghost-btn-border" not in body and "btn-quiet-bg" not in body


def test_hover_takes_the_deeper_accent_through_the_same_property():
    assert "--button-ground: var(--accent-surface-hover)" in _body(DOCK, ".story-mode-btn:is(:hover, :focus-visible, :has(:focus-visible))")


def test_the_generic_summary_rules_leave_it_alone():
    """They weigh no more than the element, so the class wins whatever it says."""
    assert _body(MISC, "summary").count("background: var(--btn-quiet-bg)") == 1
    hover = "background: var(--ghost-btn-bg)"
    assert hover in _body(MISC, "summary:where(:hover, :focus-visible, :has(:focus-visible))")
    assert not re.search(r"\nsummary:not\(", MISC)
