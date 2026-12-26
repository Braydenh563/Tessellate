"""Source text: the popup is browser DOM and a notebook sync that the fake transport cannot drive, so the parts it
depends on are asserted on the code (driven by hand in Chromium: only ticked sections change, Undo puts them back).
"""

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
APPEARANCE = (JS / "settings-appearance.js").read_text(encoding="utf-8")


def _block(start: str, end: str) -> str:
    return APPEARANCE[APPEARANCE.index(start) :].split(end)[0]


def test_every_key_a_section_resets_is_one_the_app_reads():
    keys = re.findall(r'"([A-Za-z][\w-]*)"', _block("const RESET_KEYS = {", "\n  };"))
    assert len(keys) > 30
    rest = "".join(p.read_text(encoding="utf-8") for p in sorted(JS.glob("*.js"))).replace(_block("const RESET_KEYS = {", "\n  };"), "")
    assert [k for k in keys if not re.search(rf"""["']{k}["']""", rest)] == []


def test_nothing_ticked_cannot_be_confirmed():
    #: The section list became the dialog every reset asks through (L-ui-modernisation-6553).
    assert "press.disabled = !on && !allowNone" in (JS / "reset-ask.js").read_text(encoding="utf-8")


def test_the_resets_own_undo_is_not_covered_by_a_changed_setting_notice():
    #: The notebook copy's own notice had an Undo too, on top, and it put nothing back.
    after = _block("resetAppearance.after = ", "\n  };")
    assert after.index("resetAppearance.quiet()") < after.index("flushUiState()")
    assert "resetAppearance.quiet()" in _block("resetAppearance.undo = () => {", "\n    };")
    seen = (JS / "settings-data.js").read_text(encoding="utf-8")
    assert 'c.key.startsWith("status_bar_")' in seen
