"""UI_MODERNISATION Phase 12 decision 1 (the owner, 2026-10-10: "too large
spacing and margins around them and gaps around panels ... like the vs code
ui"): panel padding 12px and the sidebar gutter 8px. Measured before at 1440:
a panel 16/20px, the gutter (window to sidebar, sidebar to content) 16px.
On the scale those are `--space-5` (0.8rem) and `--space-3` (0.5rem).

Reads source text because: the padding and gutter are token values the panels share;
the measured pixels are in HISTORY (1440 sweep), and the tokens are what a later edit
would move.
"""

import re
from pathlib import Path

TOKENS = Path("frontend/css/00-tokens-shell.css").read_text(encoding="utf-8")


def test_the_gutter_is_eight():
    assert re.search(r"^\s*--page-gutter: var\(--space-3\);", TOKENS, re.M)


def test_a_panel_pads_twelve_on_all_sides():
    assert "--card-pad-y: var(--space-5);\n  --card-pad-x: var(--space-5);" in TOKENS
    # One size: the compact override it replaces would now repeat it.
    assert ".card.compact,\n.sidebar-panel,\n.dash-widget {" not in TOKENS
