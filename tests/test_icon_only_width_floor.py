"""Source text: the box size comes from the cascade in a browser and the suite has no layout engine; the iconfloor sweep measures it live.

iconfloor.js: an icon-only button under a finger is 44px on both sides.
The height already took the floor; the header's squares, the Local chip, the
split button's halves, the document back crumb and the capture bar's icons
kept a 36px or 28px side.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._css_paths import css08_text

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _rule(file: str, selector: str) -> str:
    text = css08_text() if file == "08-consistency.css" else (CSS / file).read_text(encoding="utf-8")
    start = text.index(selector + " {")
    return text[start : text.index("}", start)]


def test_the_header_squares_take_the_touch_floor_on_width():
    body = _rule("05-sidebars-themes.css", "#top-bar :is(.header-cluster, .notif-wrap) > button.icon-only")
    assert "min-width: max(var(--header-control-h), var(--target-min))" in body


def test_the_local_chip_icon_takes_the_floor_on_both_sides():
    text = (CSS / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    # The other branch's width already takes the floor (`max(..., --target-min)`); either form passes.
    chip = re.search(r"#top-bar \.header-cluster > \.privacy-chip \{\s*width: (?:var\(--header-control-h\)|max\(var\(--header-control-h\), var\(--target-min\)\));(.*?)\}", text, re.S)
    assert chip and "min-width: var(--target-min)" in chip.group(1) and "min-height: var(--target-min)" in chip.group(1)


def test_split_button_halves_doc_back_and_capture_icons_take_the_floor():
    assert "min-width: var(--target-min)" in _rule("library-lazy.css", ".split-button > .split-button-main,\n.split-button .split-button-caret")
    assert "min-width: var(--target-min)" in _rule("05-sidebars-themes.css", ".doc-dock-identity > .doc-back")
    assert "max(var(--control-h-body), var(--target-min))" in _rule("08-consistency.css", ".capture-bar-row .capture-bar-input,\n.capture-bar-row .capture-bar-icon")
