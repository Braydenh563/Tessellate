"""A Notes sub-tab's panel fades in when you switch to it (L414).

`@starting-style` cannot tell a section switch from its page arriving (the
note above `.tab-page:not(.hidden)`, 08-consistency.css), so the panel was
left unfaded. `showNotesSection` names the switch with a class instead, and
only when the Notes page is already on screen, so an arrival never fades twice.

Reads source text because the fade is a browser animation that no unit route can observe.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text
from tests._css_paths import css_text


def _body() -> str:
    js = app_js_text()
    start = js.index("function showNotesSection(")
    return js[start : js.index("\n}\n", start)]


def test_switch_names_itself_with_a_class():
    body = _body()
    assert "section-arriving" in body
    # Only a panel that was hidden, and only on a page already shown.
    assert "wasHidden" in body and 'classList.contains("hidden")' in body
    # The class is taken off again, so the next switch can fade.
    assert 'classList.remove("section-arriving")' in body or 'remove("section-arriving")' in body


def test_fade_is_opacity_only_over_the_ui_token():
    css = css_text()
    rule = re.search(r"\.section-arriving\s*\{([^}]*)\}", css)
    assert rule, ".section-arriving rule missing"
    assert "var(--ui-base)" in rule.group(1) and "section-in" in rule.group(1)
    frames = re.search(r"@keyframes section-in\s*\{([^}]*\{[^}]*\})", css)
    assert frames and "opacity" in frames.group(1) and "translate" not in frames.group(1)
