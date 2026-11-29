"""Toasts are not drawn over the lock screen (forgotpw.js, 2026-11-29).

`#toast-box` sits above every dialog and the lock overlay sits at 50, so the
search-by-meaning offer covered the forgot-password card at 390 and took its
submit click. The browser half is `scratchpad/ui-sweeps/forgotpw.js`; this
keeps the rule and its exception for the password prompt over an open app.
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css"


def test_toast_box_hides_while_locked_but_not_for_the_prompt() -> None:
    text = CSS.read_text(encoding="utf-8")
    rule = re.search(r"body:has\(#lock-overlay:not\(\.hidden\):not\(\[data-mode=\"prompt\"\]\)\) #toast-box \{([^}]*)\}", text)
    assert rule, "the locked-screen toast rule is gone"
    assert "visibility: hidden" in rule.group(1)
