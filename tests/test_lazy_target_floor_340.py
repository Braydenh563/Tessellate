"""Source text: the sizes are CSS that only a browser measures, so this pins the rules.

L-ui-modernisation-340: controls that live in lazy surfaces keep the hit-target floor.

Measured 2026-12-06 (Fable extras audit): accent swatches 35x35 and Questions source links 30 high at 390, the OCR find
input 20 high at 1440. Each now carries `--target-min` (28 px, 44 on a touch screen), the floor DESIGN.md's "Hit
targets" names; this lint holds the rule for the lazy overlays that the shared size lint does not read."""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"

# file, selector, the property that must reference the floor
FLOORED = [
    ("02-chat-graph.css", ".accent-swatch", "min-height"),
    ("questions-lazy.css", ".question-row .question-answer-link", "min-height"),
    ("questions-lazy.css", ".question-group-link", "min-block-size"),
]


def _block(text: str, selector: str) -> str:
    match = re.search(r"(?m)^" + re.escape(selector) + r" \{([^}]*)\}", text)
    assert match, selector
    return match.group(1)


def test_lazy_controls_reference_the_target_floor():
    """Lazy controls reference the target floor: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    for name, selector, prop in FLOORED:
        block = _block((CSS / name).read_text(encoding="utf-8"), selector)
        assert re.search(prop + r": var\(--target-min\)", block), (name, selector)


def test_the_ocr_find_field_takes_its_floor_from_the_search_field_recipe():
    """The reader's find box is the `.search-field` well (L-ui-modernisation-486), so its touch floor is the recipe's."""
    css = (CSS / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert re.search(r"pointer: coarse\) \{\s*\.search-field \{\s*height: var\(--target-min\)", css)
    html = (CSS.parent / "surfaces" / "ocr.html").read_text(encoding="utf-8")
    assert re.search(r'<div class="search-field">\s*<i class="ph ph-magnifying-glass search-field-icon"[^>]*></i>\s*<label[^>]*>[^<]*</label>\s*<input id="ocr-find"[^>]*search-field-input', html)
