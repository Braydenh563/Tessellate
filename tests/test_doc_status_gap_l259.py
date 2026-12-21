"""Source text: a CSS block nesting cannot be asserted from Python, and the measured gap needs a browser (see the sweep numbers below).
Measured 1280x720 to 2560x1440: the editor ended 49.6px above the status bar before, 14.4px after; the cause was `.doc-status { margin: 0 }` inside `@media (hover: none)`.
"""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css"


def _depth_at(text: str, index: int) -> int:
    return text.count("{", 0, index) - text.count("}", 0, index)


def test_the_status_line_margin_applies_to_every_pointer():
    text = CSS.read_text(encoding="utf-8")
    at = text.index("\n.doc-status {\n  margin: 0;")
    assert _depth_at(text, at) == 0


def test_an_empty_status_line_takes_no_flex_gap():
    # The rule joined the shared visually-hidden recipe (no new literal height).
    text = (CSS.parent / "00-tokens-shell.css").read_text(encoding="utf-8")
    block = text[text.index(".doc-status:empty {") :].split("}")[0]
    assert "position: absolute" in block
