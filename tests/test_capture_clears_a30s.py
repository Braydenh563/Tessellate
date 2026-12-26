"""INBOX 1567 (the owner, 2026-11-03): "for the note capture subtab, should there be a clear for the title
only, the body only and clear all?? instead of just a clear all?"

The title and the body each get their own x (shown while the field has text); the existing Clear stays as
Clear all. Each is one undo step and its toast says what it cleared.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parent.parent
INDEX = index_html_text()
COMPOSER_CSS = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
CLEAR = (ROOT / "frontend" / "js" / "field-clear.js").read_text(encoding="utf-8")


def _rule(sheet: str, selector: str) -> str:
    found = [m.group(1) for m in re.finditer(r"(?:^|[}/])\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", sheet)]
    assert found, f"no rule for {selector}"
    return found[-1]



def _composer() -> str:
    start = INDEX.index('<div class="note-composer">')
    return INDEX[start : INDEX.index('id="entry-attachment-chips"', start)]


def test_the_title_and_the_body_each_have_their_own_x_and_clear_all_keeps_its_place():
    # The two x buttons are built by field-clear.js before their field (the boot page is
    # at its element cap), so the recipe is read from the builder, not from index.html.
    composer = _composer()
    for ident, field, label in (("capture-clear-title", "entry-title", "Clear the title"), ("capture-clear-body", "entry-content", "Clear the note")):
        assert re.search(rf'button: "{ident}",\s*fields: \["{field}"\],\s*inline: "{label}"', CLEAR)
        assert f'id="{field}"' in composer
    build = CLEAR[CLEAR.index("function fieldClearInline(spec)") :]
    build = build[: build.index("\n    }\n")]
    assert '"ghost icon-only small field-clear field-clear-inline hidden"' in build
    assert '"ph ph-x"' in build and ".before(anchor)" in build, "the anchor sits before its field (or the line numbers' wrap around it), at its top edge"
    all_tag = re.search(r'<button[^>]*id="capture-clear"[^>]*>', composer).group(0)
    assert 'title="Clear all"' in all_tag and 'aria-label="Clear all"' in all_tag


def test_each_x_is_a_field_clear_row_that_names_what_it_cleared_in_its_toast():
    assert re.search(r'button: "capture-clear-title",\s*fields: \["entry-title"\]', CLEAR)
    assert re.search(r'button: "capture-clear-body",\s*fields: \["entry-content"\]', CLEAR)
    assert 'said: "Cleared the title."' in CLEAR and 'said: "Cleared the note."' in CLEAR
    assert 'said: "Cleared everything."' in CLEAR
    assert "spec.said" in CLEAR
    # one undo step each, labelled by what it was
    assert re.search(r"pushUndo\(spec\.undoLabel", CLEAR)


def test_the_x_sits_on_the_field_top_right_and_the_text_keeps_clear_of_it():
    rule = _rule(COMPOSER_CSS, ".field-clear-anchor")
    assert "height: 0" in rule and "position: relative" in rule
    inline = _rule(COMPOSER_CSS, ".field-clear-anchor > .field-clear-inline")
    assert "position: absolute" in inline and "z-index" in inline
    assert "padding-right: calc(var(--target-min) + var(--space-3))" in _rule(COMPOSER_CSS, ".note-composer > #entry-title")
    # At 1100px and up the composer is two columns: the x's row spans them as the title does, or it stood 266px short of the
    # field's end with a long title running under it. The writing box too (its wrapper is the grid's child, not #entry-content):
    # it stood 867px wide in an 1126px field, and in the 260px second column until this file's rows had loaded.
    assert re.search(r"\.note-composer > \.field-clear-anchor,\s*\.note-composer > \.gutter-wrap,\s*#entry-title,[^{]*\{\s*grid-column: 1 / -1;", COMPOSER_CSS)
