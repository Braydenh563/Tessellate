"""The phone's reader is the whole screen even though `.ocr-card` loads after the recipe (libreader sweep).

`.ocr-card` (library-lazy.css, loaded with the Library bundle) sets `width: min(96vw, ...)` and
`height: min(92vh, ...)`, and it loads after 10-responsive.css's `.sheet-card-page`, so at 390 the
reader was 374x776 starting at y=68 instead of the screen. The page variant must win on a phone.

Reads source text because: which rule wins is a cascade in a browser and the
suite has no layout engine; the libreader sweep measures the box live.
"""

from __future__ import annotations

import re

from tests._css_paths import CSS_DIR


def test_the_reader_page_variant_beats_the_cards_own_size() -> None:
    css = (CSS_DIR / "library-lazy.css").read_text(encoding="utf-8")
    m = re.search(r"@media \(max-width: 599\.98px\) \{\s*\.ocr-card\.sheet-card-page \{([^}]*)\}", css)
    assert m, "no phone rule sizing .ocr-card.sheet-card-page"
    body = m.group(1)
    assert re.search(r"width:\s*100%", body) and re.search(r"height:\s*100dvh", body)
