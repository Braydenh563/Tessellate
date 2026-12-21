"""Source text: the phone Settings sheet's head sits below the notch (L-ui-modernisation-1361)."""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR


def test_settings_sheet_pads_its_top_by_the_safe_area():
    """A source check: the notch inset is only non-zero on a real phone, so no headless run can assert the padding; the rule is read instead (L-ui-modernisation-1361)."""
    css = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")
    block = re.search(r"#settings-modal\.modal-overlay > div \{(.*?)\}", css, re.S)
    assert block and "env(safe-area-inset-top, 0px)" in block.group(1)
