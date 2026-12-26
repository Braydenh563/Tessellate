"""Source text: a one-frame paint gap cannot be asserted without a browser; the guard is read here and measured in Chromium (scratchpad/flicker8.js). A sub-tab strip keeps its opaque ground while its page is hidden (the owner, 2026-12-13).

"when switching from library to notes tab, the subtab bar flickers": leaving a scrolled Notes page
for Library cleared the Notes strip's `data-scrolled`, and the sync that gives it back runs a frame
after the switch, so the strip came back see-through for a frame (measured transparent at 122ms,
opaque at 135ms). Only bars outside a hidden page are cleared now.
"""
import re

from tests._app_js import app_js_text


def _sync_body() -> str:
    text = app_js_text()
    start = text.index("function syncScrollEdges()")
    return text[start : text.index("\n}\n", start)]


def test_the_clear_skips_bars_on_hidden_pages():
    body = _sync_body()
    clear = body[body.index("if (handled) return;") :]
    assert re.search(r'querySelectorAll\("\[data-scrolled\]"\)\)\s*\{\s*if \(!bar\.closest\("\.tab-page\.hidden"\)\) bar\.removeAttribute', clear)


def test_no_unconditional_clear_is_left():
    body = _sync_body()
    assert not re.search(r'\[data-scrolled\]"\)\)\s*\{\s*bar\.removeAttribute', body)
