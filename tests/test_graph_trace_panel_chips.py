"""The graph Trace panel: a route reads as chip, arrow, chip, and its
"Generate from path" opener is an enabled filled button (L-graph-22) with a split-menu
chevron (owner's bugs, three of them)."""

from __future__ import annotations

import re

from tests._css_paths import FRONTEND_DIR
from tests._app_js import with_pieces

CSS = FRONTEND_DIR / "css"


def _rule(text: str, selector: str) -> str:
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    assert m, selector
    return m.group(1)


def test_the_route_arrow_is_visible_and_the_reason_is_not_a_line_of_text():
    css = (CSS / "graph-lazy.css").read_text(encoding="utf-8")
    arrow = _rule(css, ".graph-trace-arrow-icon")
    # --border is a 10% hairline (1.2:1); an arrow needs the muted ink (3:1+).
    assert "var(--border)" not in arrow
    assert "var(--muted)" in arrow
    js = with_pieces("graph.js")
    # The reason rides on the tooltip and for screen readers, not as a visible run.
    assert 'how.className = "graph-trace-connector-label visually-hidden"' in js


def test_the_story_opener_rests_as_the_filled_button_with_token_gaps():
    """Reads CSS because a resting recipe (fill, gap tokens) is a stylesheet fact; the contrast is measured in test_trace_story_contrast_h."""
    # Intent moved with L-graph-22 (owner bug H, tests/test_trace_story_contrast_h.py): it is the trace card's one
    # action, so it is the filled recipe, not the secondary ghost; it stays enabled-looking and keeps the token gap.
    css = (CSS / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    opener = _rule(css, ".story-mode-btn")
    assert "var(--on-accent)" in opener and "var(--accent-surface)" in opener
    assert "var(--btn-quiet-bg)" not in opener and "var(--ghost-btn-border)" not in opener
    assert "display: inline-flex" in opener
    assert "gap: var(--space-2)" in opener


def test_the_story_chevron_is_standard_size_and_turns_open_and_only_the_turn_is_dropped_when_reduced():
    css = (CSS / "graph-lazy.css").read_text(encoding="utf-8")
    assert "[open] > summary > .doc-toolbar-menu-caret" in css
    caret = _rule(css, ".graph-trace-story > summary > .doc-toolbar-menu-caret")
    assert "font-size: 1em" in caret
    assert "opacity: 1" in caret
    # The turned chevron is the open state, so reduced motion keeps it. The
    # caret has no transition of its own, so there is no turn to drop: a
    # reduced-only rule here was a no-op, and the motion lints
    # (test_motion_resolved, test_motion_tokens) leave the polish to `--ui-*`.
    assert "transform: none" not in caret and "transition" not in caret
    assert "prefers-reduced-motion" not in css
