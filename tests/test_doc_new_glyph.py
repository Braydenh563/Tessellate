"""Devibecode documents pass (L-world-class-106, 22.4): New never renders empty.

The Recent head's New hides its plus glyph while its word shows (library-lazy.css), and
hides its word under 16rem of sidebar or under 1100px (04 and 10). At 1366x768 the sidebar
is under 16rem, so both were hidden and New drew as a 26x32 blue block with nothing in it.
The glyph stays at every width (the rule that hid it is gone).
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR

CSS = (CSS_DIR / "library-lazy.css").read_text(encoding="utf-8")


def test_new_never_hides_its_glyph() -> None:
    assert not re.search(r"\.doc-new-split #doc-new \.ph-lead\s*\{[^}]*display:\s*none", CSS)


def test_the_shortcut_hint_keys_use_a_type_token_not_0_9em() -> None:
    """`.doc-hint kbd` drew 11.52px (0.9em of 12.8), a size no token holds and under 12."""
    from tests._css_paths import CSS_FILES

    css = "\n".join(p.read_text(encoding="utf-8") for p in CSS_FILES)
    m = re.search(r"\.doc-hint kbd \{[^}]*\}", css)
    assert m and "font-size: var(--text-xs)" in m.group(0)
