"""Source text: the markup and script are asserted as text, the live numbers are in the CHANGELOG line. L-ui-modernisation-609: no control loses its focus ring unannounced, and a tab switch from the body starts the Tab walk in the page.

Measured at 1440 (scratchpad sweep, every focusable control of Dashboard, Notes, Chat, Library, Timeline and Reminders focused from the keyboard, own and four ancestors' outline, shadow, border and colour compared): 0 without a visible change. The chat box, the capture card's body and tags ring their container (`.chat-dock:focus-within`, `.note-composer:has(:focus-visible)`), which is why the field itself shows nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: Rules that remove the outline of an element with no `:focus` in the selector. Each is an editing surface or a canvas
#: part whose caret or container is the cue; a new one needs a ring of its own and a line here saying where it is.
UNCONDITIONAL = {
    ".ask-chart-pt",
    ".whiteboard-container",
    ".command-palette-input",
    ".farewell-card h1",
    ".wb-map-text",
    ".dgm-seqmark.dgm-target",
    ".wb-shape-label-editor",
    "#wb-outline-tree .wb-outline-row.is-editing > .wb-outline-text",
    ".sp-text-editor",
    # The new design: Find's one box (its window opens with the caret in it), a recording's words (the caret in running
    # text) and its name, which is underlined under the caret.
    ':root[data-design="blend"] .command-palette-bar > .command-palette-input:not(#glide)',
    ':root[data-design="blend"] #meeting-transcript:not(#glide)',
    ':root[data-design="blend"] #meeting-title:not(#glide)',
}


def test_an_outline_is_not_removed_from_an_element_without_a_focus_selector():
    found = set()
    for path in (ROOT / "frontend" / "css").glob("*.css"):
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"([^{}@;]+)\{([^{}]*)\}", text):
            if re.search(r"outline:\s*(none|0)\s*;", body.strip() + ";") and ":focus" not in sel:
                found.add(" ".join(sel.split()))
    assert found == UNCONDITIONAL, sorted(found ^ UNCONDITIONAL)


def test_a_tab_switch_from_the_body_moves_focus_into_the_page():
    js = (ROOT / "frontend" / "js" / "navigation-tabs.js").read_text(encoding="utf-8")
    assert 'document.getElementById(`tab-${name}`)?.focus({ preventScroll: true })' in js
    assert "document.activeElement === document.body" in js
