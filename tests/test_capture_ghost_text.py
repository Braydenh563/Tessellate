"""Source text: the capture box's live editor wears the textarea it is mounted
over, so the ghost text keeps its size and place on the first click (owner,
2026-12-13: it "moves a little up and to the left and then goes smaller").
Measured in the app with scratchpad/ui-sweeps/capghost.js: 16px at (300, 207)
before and after the click, where the editor drew 14.7px at (299, 204)."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(text: str, selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    assert match, selector
    return match.group(1)


def test_the_capture_editor_matches_its_textarea():
    lazy = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    editor = _rule(lazy, ".note-surface:has(> #entry-content) .cm-editor .cm-content")
    box = _rule((CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8"), ".note-composer #entry-content")
    assert "font-size: var(--text-body);" in editor
    for line in ("padding: var(--space-4);", "padding-right: calc(var(--target-min) + var(--space-3));"):
        assert line in box and line in editor, line
