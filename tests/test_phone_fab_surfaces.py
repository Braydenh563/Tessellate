"""The phone's floating New button is re-run when the page that holds it is built.

`notes-new-note` and `library-new-doc` live in lazy surfaces (`data-surface="notes"`,
`"library"`), absent at boot, so `initPrimaryFab` must re-run `floatPrimaryActions`
for those too (phonecapture sweep: the New note button stayed in the dock at 390).

Reads source text because: the floating happens in phone-shell.js in a
browser and the suite has no DOM; the phonecapture sweep measures it live.
"""

from __future__ import annotations

import re

from tests._app_js import app_js_text


def test_every_surface_holding_a_fab_re_floats_it() -> None:
    js = app_js_text()
    m = re.search(r'for \(const name of \[([^\]]*)\]\) onSurface\(name, \(\) => floatPrimaryActions', js)
    assert m, "initPrimaryFab no longer re-floats per surface"
    for name in ("notes", "library", "reminders", "timeline", "graph"):
        assert f'"{name}"' in m.group(1), name
