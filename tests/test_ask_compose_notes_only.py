"""The Ask box's code (the `askCompose` bundle: citation-peek, entry-card,
answer-kit, ask-compose, ask-browser; about 180 KB) is fetched when the Notes
tab is on screen, not by every status poll (L-world-class-844, PF4: 5 scripts
at 0.5 s of a Dashboard boot, nothing on the first screen calls them).

The switch's state must still be right when Notes is shown, so the same bundle
is asked for by the first status poll that finds Notes open, and by the press
that opens the tab.

Reads source text because the bundle's lazy loading is decided by what the boot script text names and when, which no unit under Python can run.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def _function(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start)]


def test_the_status_poll_loads_the_ask_bundle_only_with_notes_shown():
    js = app_js_text()
    sync = _function(js, "syncModelGatedControls")
    assert 'if (document.body.dataset.tab === "notes") ensureModule("askCompose");' in sync
    assert not re.search(r'(?m)^\s*ensureModule\("askCompose"\);', sync)


def test_opening_notes_loads_the_ask_bundle():
    js = app_js_text()
    reveal = _function(js, "revealTab")
    assert 'if (name === "notes") ensureModule("askCompose");' in reveal
