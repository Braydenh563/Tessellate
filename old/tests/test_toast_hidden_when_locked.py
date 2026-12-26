"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

Toasts are not drawn over the lock screen (forgotpw.js, 2026-11-29).

`#toast-box` sits above every dialog and the lock overlay sits at 50, so the
search-by-meaning offer covered the forgot-password card at 390 and took its
submit click. The browser half is `scratchpad/ui-sweeps/forgotpw.js`; this
keeps the rule and its exception for the password prompt over an open app.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import app_js_text

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css"


def test_toast_box_hides_while_locked_but_not_for_the_prompt() -> None:
    # The rule keys on `body.notebook-locked` (was `body:has(#lock-overlay...)`);
    # settings-wiring.js sets the class, and leaves it off for the password prompt.
    """Source text: visibility under the lock screen is a cascade a browser resolves; this pins the rule and its exception."""
    text = CSS.read_text(encoding="utf-8")
    rule = re.search(r"body\.notebook-locked #toast-box \{([^}]*)\}", text)
    assert rule, "the locked-screen toast rule is gone"
    assert "visibility: hidden" in rule.group(1)
    js = app_js_text()
    #: `lockSeen.quiet` now also repaints the title (`paintTitle()`, status.js), so the toggle sits inside a comma expression; the rule it pins is the same.
    quiet = re.search(r"lockSeen\.quiet = \(\) => (?:\(|\{\n  const behind = )?document\.body\.classList\.toggle\(\"notebook-locked\",([^\n]*)", js)
    assert quiet, "nothing sets notebook-locked"
    assert 'classList.contains("hidden")' in quiet.group(1)
    assert 'dataset.mode !== "prompt"' in quiet.group(1), "the prompt over an open app keeps its toasts"
