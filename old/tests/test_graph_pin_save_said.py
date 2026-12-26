"""Source text: a failed pin write must be said, and an empty catch after a write is only visible in the source.

L-graph-48 (deep audit 2026-12-06 graph #16): `gcTogglePin` ended in
`graphPinSave(...).catch(() => {})`, so a pin the server refused looked
pinned and was gone after a reload, with nothing said. Every pin write in the
canvas now says when it failed.
"""

import re

from tests._app_js import frontend_text


def test_no_pin_write_swallows_its_failure():
    src = frontend_text("graph-canvas-pointer.js")
    catches = re.findall(r"graphPinSave\([^)]*\)\.catch\(\(([^)]*)\) => \{([^}]*)\}", src)
    assert catches, "the pin writes are found"
    for arg, body in catches:
        assert "toast(" in body and arg, body
