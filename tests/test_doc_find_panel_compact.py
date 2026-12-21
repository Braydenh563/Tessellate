"""Source text: the panel is DOM built by script, so the order and classes are read from it.

The document find panel is one compact floating widget (owner bug, 2026-12-20): at 1500px the library's
panel wrapped onto three rows (about 270px), the current match drew two boxes and an outline.
Source text: the panel is built by `docFindPanel` (documents-find-panel.js), laid out by library-lazy.css."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOAD = (ROOT / "frontend/js/documents-find-panel.js").read_text(encoding="utf-8")
VIEW = (ROOT / "frontend/js/documents-view.js").read_text(encoding="utf-8")
THEME = (ROOT / "frontend/js/documents-cm-theme.js").read_text(encoding="utf-8")
WIRING = (ROOT / "frontend/js/documents-wiring.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
SCOPE = ":is(.doc-editor, .note-surface)"


def _panel() -> str:
    start = LOAD.index("function docFindPanel(")
    return LOAD[start : LOAD.index("\n  }\n", start)]


def _rule(selector: str) -> str:
    start = CSS.index(selector + " {")
    return CSS[start : CSS.index("}", start)]


def test_the_panel_is_the_apps_own_not_the_librarys_default():
    assert "createPanel: (view) => docFindPanel(" in LOAD
    assert "docCmSearch(CM" in VIEW and "docCmSearch(CM" in WIRING
    assert "docCmSearchCount" not in VIEW and "CM.search.search({ top: true })" not in VIEW


def test_collapsed_row_has_chevron_field_count_step_toggles_scope_close_in_that_order():
    body = _panel()
    assert "[chevron, search, tools, replace, acts]" in body
    order = ["[count, ", 'step("prev"', 'step("next"', "...buttons", "docFindScopeMenu(CM, view)", ", close]"]
    at = [body.index(word) for word in order]
    assert at == sorted(at), at
    toggles = LOAD[LOAD.index("function docFindToggles(") : LOAD.index("function docFindScopeMenu(")]
    assert [toggles.index(f'make("{n}"') for n in ("case", "word", "regexp")] == sorted(toggles.index(f'make("{n}"') for n in ("case", "word", "regexp"))
    assert 'setAttribute("aria-expanded"' in body and 'aria-controls' in body
    assert '"main-field"' in body, "the library's openSearchPanel focuses [main-field]"


def test_replace_row_follows_with_replace_then_replace_all():
    body = _panel()
    # The Replace and Replace all buttons moved into docFindReplaceRow (the 100-line cap); the panel still places the row after the field.
    start = LOAD.index("function docFindReplaceRow(")
    row = LOAD[start : LOAD.index("\n  }\n", start)]
    at = [row.index('docFindButton("replace-one"'), row.index('docFindButton("replace-all"')]
    assert at == sorted(at) and 'field("replace"' in body and "docFindReplaceRow(" in body
    assert "[chevron, search, tools, replace, acts]" in body


def test_options_are_icon_toggles_with_pressed_state_and_tooltips():
    body = _panel()
    toggles = LOAD[LOAD.index("function docFindToggles(") : LOAD.index("function docFindScopeMenu(")]
    for glyph, title in (("Aa", "Match case"), ("ab", "Whole word"), (".*", "Regular expression")):
        assert f'"{glyph}", "{title}"' in toggles, glyph
    assert 'setAttribute("aria-pressed"' in toggles + body
    on = _rule(f'{SCOPE} .cm-search .cm-search-toggle[aria-pressed="true"]')
    assert "background:" in on and "var(--accent" in on


def test_scope_is_one_menu_not_two_buttons():
    menu = LOAD[LOAD.index("function docFindScopeMenu(") : LOAD.index("function docFindPanel(")]
    assert 'name: "all-documents"' not in LOAD and 'name: "replace-in-all"' not in LOAD
    assert "docFindInDocuments(" in menu and "openDocReplace({" in menu
    assert "Find in all documents" in menu and "Replace in all documents" in menu and "kebabMenu(" in menu


def test_enter_steps_and_escape_closes_through_the_librarys_scopes():
    # The keys moved out of the panel into docFindKeys (b9e4854f); the panel still wires them.
    assert "docFindKeys(CM, view, dom, search, replace)" in _panel()
    start = LOAD.index("function docFindKeys(")
    body = LOAD[start : LOAD.index("\n  }\n", start)]
    assert "runScopeHandlers(view, event, \"search-panel\")" in body
    assert "CM.search.findPrevious" in body and "CM.search.findNext" in body and "docFindReplaceNext" in body
    assert "event.shiftKey" in body


def test_the_panel_floats_at_the_top_right_and_never_pushes_the_page_down():
    top = _rule(f"{SCOPE} .cm-panels.cm-panels-top")
    assert "position: absolute;" in top and "min(640px" in top
    assert "inset-inline-end:" in top and "z-index:" in top and "box-shadow:" in top
    assert "backdrop-filter" not in top, "an opaque card: no blur to add to the glass-off list"


def test_the_collapsed_row_is_one_line_and_the_replace_row_hides_when_collapsed():
    grid = _rule(f"{SCOPE} .cm-search")
    assert "display: grid;" in grid
    assert "display: none;" in _rule(f"{SCOPE} .cm-search [hidden]")
    assert "overflow-wrap" not in grid


def test_a_match_is_one_fill_and_the_current_one_a_stronger_fill_with_no_outline():
    assert '".cm-searchMatch.cm-searchMatch-selected": { outline' not in THEME
    assert re.search(r'"\.cm-searchMatch\.cm-searchMatch-selected": \{ backgroundColor: "[^"]*var\(--accent\)', THEME)
    assert re.search(r'"\.cm-searchMatch": \{ backgroundColor: "[^"]*var\(--accent', THEME)
    #: the selection-match highlighter drew a second box over every other match while the panel is open
    veil = _rule(f"{SCOPE} .cm-editor:has(.cm-search) .cm-selectionMatch")
    assert "background: transparent" in veil or "background-color: transparent" in veil
