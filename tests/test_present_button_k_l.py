"""Source text: the Present button and the page control are markup, CSS and frontend JS that pytest cannot render.

K: a visible Present button in the board and map top bar. L: the presentation bar's page control is one compact piece.

Reads source text because both are markup and CSS facts (no unit can assert a rendered width). Measured in the running app (a throwaway Playwright probe, since removed for the scratchpad cap):
the bar went from 603px to 381px at 1440, both themes; the page control is 143px (it was a 37px field beside a 320px
pill); the five icon buttons are 36 x 36 with 8px gaps; the picker reads in body colour.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "css" / "library-lazy.css").read_text(encoding="utf-8")
PRESENT = (ROOT / "js" / "whiteboard-present.js").read_text(encoding="utf-8")
COMMANDS = (ROOT / "js" / "whiteboard-commands.js").read_text(encoding="utf-8")


def test_the_top_bar_has_a_present_button_for_boards_and_maps():
    button = re.search(r'<button id="wb-present-btn"[^>]*>', INDEX)
    assert button and "data-wb-surface" not in button.group(0), "one button, shown on a board and on a map"
    assert INDEX.index('id="wb-format-btn"') < INDEX.index('id="wb-present-btn"') < INDEX.index('class="whiteboard-floating-panel wb-rail')
    assert '#wb-present-btn' in PRESENT and "wbStartPresenting();" in PRESENT


def test_the_map_has_its_own_palette_row():
    assert 'id: "present-map"' in COMMANDS and 'label: "Present branches"' in COMMANDS
    assert re.search(r'id: "present-map"[^\n]*surface: "map"', COMMANDS)


def test_the_page_control_sizes_to_its_words_and_reads_in_body_colour():
    #: The top-level rule (a phone band's own rule for the same selector sits earlier, indented in its @media).
    slot = CSS[CSS.index("\n.wb-present-count.wb-present-pick-slot {") :].split("}")[0]
    assert "width: auto;" in slot and "max-width: min(20rem, 50vw);" in slot
    pick = CSS[CSS.index(".wb-present-bar .wb-present-pick {") :].split("}")[0]
    assert "color: var(--text);" in pick
    assert "position: absolute" not in CSS[CSS.index(".wb-present-pick-caret {") :].split("}")[0]


def test_the_page_number_sits_inside_the_one_control():
    assert "slot?.prepend(host)" in PRESENT
    assert "of ${steps.length} \\u00b7 ${steps[at].title()}" in PRESENT
