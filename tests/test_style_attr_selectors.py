"""Source text: a selector's cost shows only in a traced restyle, not in a DOM a test can assert on.

No CSS selector reads the inline `style` attribute (L-general-1778).

`[style*="width"]` and its like make the `style` attribute a selector
feature, so the engine checks every inline style write in the page against
it; the companion alone writes hundreds a second while it moves. A panel's
own size is a class instead (`panel-sized-w`, `panel-sized-h`, set by
panel-movable.js beside the width and height it writes).
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css"


def test_no_selector_reads_the_style_attribute() -> None:
    found = []
    for path in sorted(CSS.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r"\[\s*style\s*[\]~|^$*=]", text):
            found.append(f"{path.name}:{text.count(chr(10), 0, m.start()) + 1}")
    assert not found, found


def test_the_panel_size_classes_follow_the_size_written() -> None:
    js = (CSS.parent / "js" / "panel-movable.js").read_text(encoding="utf-8")
    assert 'classList.toggle("panel-sized-w", st.w !== null)' in js
    assert 'classList.toggle("panel-sized-h", st.h !== null)' in js
    css = (CSS / "panel-movable-lazy.css").read_text(encoding="utf-8")
    assert ".panel-movable-on.panel-sized-w" in css and ".panel-movable-on.panel-sized-h" in css
