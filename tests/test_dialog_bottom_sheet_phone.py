"""L454: native dialogs are bottom sheets on a phone (anchored to the bottom, full width)."""

from __future__ import annotations

import re

from tests._css_paths import css_text


def test_native_dialogs_sit_at_the_bottom_edge_on_a_phone() -> None:
    css = css_text()
    block = re.search(r"@media \(max-width: 599\.98px\) \{\s*dialog\.space-dialog\[open\] \{([^}]*)\}", css)
    assert block, "no phone bottom-sheet rule for dialog.space-dialog"
    body = block.group(1)
    assert "margin: auto 0 0" in body
    assert "width: 100%" in body
    assert "var(--radius-lg) var(--radius-lg) 0 0" in body
