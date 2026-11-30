"""The "Press / for blocks and commands" hint reaches boxes in lazy surfaces when they are built (slashicons sweep).

`doc-content`, `chat-input` and the notes composer sit in surfaces built after boot, so the hint
that was applied at boot and on focus left them silent until focused.

Reads source text because: the hint is set by editor.js in a browser and the
suite has no DOM; the slashicons sweep measures it live.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text


def test_hints_are_applied_when_a_surface_is_built() -> None:
    js = frontend_text("editor.js")
    m = re.search(r"for \(const name of \[([^\]]*)\]\) onSurface\(name, editorHintAllPlaceholders\)", js)
    assert m, "no onSurface wiring for the placeholder hint"
    for name in ("notes", "chat", "documents"):
        assert f'"{name}"' in m.group(1), name
