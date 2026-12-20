"""Source text: the behaviour is measured in the running app (Playwright, 2026-12-20); here the wiring is read.

Code editor polish from the deep audit of 2026-12-19 (K-xx rows, L-documents-283 to 299).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def test_code_key_hints_stay_hidden_on_a_touch_screen():
    """L-documents-289: the code line's `display: block` out-ranked the touch rule."""
    i = CSS.index("(L-documents-289)")
    block = CSS[i : CSS.index("\n}\n}", i)] if "\n}\n}" in CSS[i:] else CSS[i : i + 600]
    assert "@media (hover: none) and (pointer: coarse)" in CSS[i - 300 : i + 400]
    assert ".doc-hint-code," in block and "display: none;" in block

