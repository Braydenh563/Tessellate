"""Source text: the bar's show is driven by a live selection in CodeMirror, measured in the app (bar at y=215 over the match before, hidden after).

L-documents-1345: stepping through find matches must not draw the selection bar over the text under the find panel."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "editor-selection-bar.js"


def test_the_bar_stands_down_while_the_selection_is_the_current_find_match():
    text = JS.read_text(encoding="utf-8")
    asked = text[text.index("function selectionIsShown") : text.index("function selectionBarRoles")]
    assert "#doc-editor .cm-searchMatch-selected" in asked
    show = text[text.index("function selectionBarShow") :]
    guard = show.index("selectionIsShown(textarea)")
    assert guard < show.index("selectionBarElement()")
    assert "selectionBarHide();\n    return false;" in show[guard : guard + 120]


def test_find_panel_buttons_have_a_visible_focus_ring() -> None:
    """L-documents-1347 audit: the glyph buttons had a transparent outline (1.0:1 against the panel)."""
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".cm-search :is(button, .kebab-opener):focus-visible {\n  outline: 2px solid var(--accent);" in css
