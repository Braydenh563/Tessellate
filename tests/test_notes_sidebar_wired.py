"""The Notes sidebar is wired when its surface is built, like the other three.

Its markup is a lazy surface (`data-surface="notes"`), so `initResizableSidebars`
finds no `#sidebar` at boot; without an `onSurface("notes", wire)` the Notes
sidebar never got its collapse toggle, which is the sheet's closer on a phone
(`phonesidebar.js` found the open Notes sheet with no closer).

Reads source text because: the wiring runs in sheets-selects.js in a browser
and the suite has no DOM; the phonesidebar sweep measures it live.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def test_every_surface_hosting_a_sidebar_wires_it() -> None:
    js = app_js_text()
    m = re.search(r'for \(const name of (\[[^\]]*\]) of?\s*\)?', js)
    m = re.search(r'for \(const name of \[([^\]]*)\]\) onSurface\(name, wire\)', js)
    assert m, "initResizableSidebars no longer wires per surface"
    assert '"notes"' in m.group(1)
