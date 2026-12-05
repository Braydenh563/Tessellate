"""A fill waiting on a surface whose control sits in a nested template is handed on, not run on null.

Reads source text because: the defect is the order of two lazy builds in the page, and the fix is one
line in `SURFACES.fill`'s flush (settings-body.js).
Measured 2026-12-05 (Playwright, 390 and 1440): typing in the palette and opening Settings then logged
"Cannot set properties of null (setting 'value')" at settings-models.js, `ask-answerer-select`'s fill.
"""

import re

from tests._app_js import all_js_text


def test_flush_hands_a_missing_control_to_the_surface_that_holds_it():
    text = all_js_text()
    flush = re.search(r"entry\.flush \|\|= \(\) => \{(.*?)\n    \};", text, re.S)
    assert flush, "SURFACES.fill's flush moved"
    body = flush.group(1)
    assert "SURFACES.fill(key, run)" in body
    assert "run(document.getElementById(key))" not in body
