"""Source text: the padding and gutter are token values the panels share; the measured pixels are in HISTORY (1440 sweep), and the tokens are what a later edit would move.

UI_MODERNISATION Phase 12 decision 1 (the owner, 2026-10-10: "too large
spacing and margins around them and gaps around panels ... like the vs code
ui"): panel padding 12px and the sidebar gutter 8px. Measured before at 1440:
a panel 16/20px, the gutter (window to sidebar, sidebar to content) 16px.
On the scale those are `--space-5` (0.8rem) and `--space-3` (0.5rem).
"""

import re
from pathlib import Path

TOKENS = Path("frontend/css/00-tokens-shell.css").read_text(encoding="utf-8")


def test_the_gutter_is_eight():
    assert re.search(r"^\s*--page-gutter: var\(--space-3\);", TOKENS, re.M)


def test_a_panel_pads_twelve_on_all_sides():
    # One size, the density-scaled 12px token (the merge kept the other branch's `--panel-pad` for L450; its compact
    # override names the panels that are not `.card`, tests/test_density_decision1_l450.py).
    assert "--panel-pad: calc(0.75rem * var(--density));" in TOKENS
    assert "--card-pad-y: var(--panel-pad);\n  --card-pad-x: var(--panel-pad);" in TOKENS
    assert "--card-pad-y: var(--space-" not in TOKENS
