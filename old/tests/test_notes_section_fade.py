"""Source text: the fade is a browser animation that no unit route can observe.

A Notes sub-tab's panel fades in when you switch to it (L414).

`@starting-style` cannot tell a section switch from its page arriving (the
note above `.tab-page:not(.hidden)`, 08-consistency.css), so the panel was
left unfaded. `showNotesSection` names the switch with a class instead, and
only when the Notes page is already on screen, so an arrival never fades twice.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text
from tests._css_paths import css_text


def _body() -> str:
    js = app_js_text()
    start = js.index("function showNotesSection(")
    return js[start : js.index("\n}\n", start)]


def test_switch_fades_the_panel_it_shows():
    body = _body()
    # Only a panel that was hidden, and only on a page already shown.
    assert "const fades = wasHidden && pageShown &&" in body and "pageArrives.fade(arriving)" in body
    # The class is taken off again, so the next switch can fade.
    fade = app_js_text().split("pageArrives.fade = ", 1)[1].split("\n};", 1)[0]
    assert 'classList.add("page-in")' in fade and 'classList.remove("page-in"), 400)' in fade and "clearTimeout(to.pageIn)" in fade
    assert 'closest(".page-in")) return;' in fade, "a section of a page that is fading in never fades inside it"


def test_fade_is_opacity_only_over_the_ui_token():
    """The one page fade since 2026-12-22; a section keeps it to opacity, so the strip above never seems to move."""
    css = css_text()
    rule = re.search(r"\n\.page-in\s*\{([^}]*)\}", css)
    assert rule and "var(--ui-base) var(--ease-out)" in rule.group(1)
    assert re.search(r"\.page-in:not\(\.tab-page\)\s*\{\s*animation-name: section-in;", css)
    frames = re.search(r"@keyframes section-in\s*\{([^}]*\{[^}]*\})", css)
    assert frames and "opacity" in frames.group(1) and "translate" not in frames.group(1)
