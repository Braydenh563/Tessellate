"""Source text: the focus-mode toasts are copy, and copy rules (sentence case, British spelling) are read off the source.

L-graph-44 (deep audit 2026-12-06 graph #12): "Focus Mode active. Showing
local neighborhood." and "Exited Focus Mode" were title case and US spelling
in an app that writes sentence case and British spelling (standing order 6).
The frontend's words carry no "neighborhood" at all.
"""

import re

from tests._app_js import JS_DIR, frontend_text


def test_focus_mode_toasts_are_sentence_case():
    for name in ("graph-popup-more.js", "graph-render.js"):
        assert "Focus Mode" not in frontend_text(name), name


def test_no_us_neighborhood_in_the_frontend_words():
    """No us neighborhood in the frontend words: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    hits = [p.name for p in sorted(JS_DIR.glob("*.js")) if re.search(r"\bneighborhoods?\b", p.read_text(encoding="utf-8"))]
    assert hits == []
