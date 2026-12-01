"""The Library's kind chips hide an empty kind with `classList.toggle(name, force)`.

`force` must be a real boolean: `undefined` makes toggle flip the class on, and
`kind.subtab` is undefined on a plain kind, so every chip that had items was
hidden (found by deepflows.js, the note flow's Bin chip).

Reads source text because: the chips are drawn by library-doc-types.js in a browser and
the suite has no DOM; deepflows.js's note flow checks the chips live.
"""
from pathlib import Path

LIBRARY = Path(__file__).resolve().parent.parent / "frontend" / "js" / "library-doc-types.js"


def test_is_empty_toggle_force_is_a_boolean():
    text = LIBRARY.read_text(encoding="utf-8")
    start = text.index('"is-empty",', text.index("button.classList.toggle("))
    force = text[start : text.index(");", start)]
    assert "Boolean(" in force, force
