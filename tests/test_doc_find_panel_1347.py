"""Source text: the panel is CodeMirror DOM built in a lazy bundle; the driven numbers are from the sweep below.

L-documents-1347: the find panel's ux-auditor findings (2026-12-21).

Measured on 8781 with a 60-line document: Esc from the scope or options menu
closed the menu and put focus on its opener, and a second Esc left the panel
open (1440 and 390); the phone panel was three rows, 159 of 426 px (37.4%);
a pressed toggle was a 10% tint and a border; Help named neither Ctrl+G nor
Shift+Enter together with the panel's keys."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")


def _keys() -> str:
    return (ROOT / "frontend/js/documents-find-panel.js").read_text(encoding="utf-8").split("function docFindKeys(", 1)[1].split("\n  }\n", 1)[0]


def test_only_an_open_menu_keeps_escape_from_the_panel() -> None:
    """The opener sits in `.menu-wrap` too: returning for it swallowed every Esc once a menu had been used."""
    keys = _keys()
    assert '.closest?.(".action-menu")' in keys
    assert '.closest?.(".menu-wrap")' not in keys


def _phone_rules() -> str:
    return CSS.split("@media (max-width: 599.98px) {\n  /* Close sits in the field row's corner", 1)[1].split("\n}\n", 1)[0]


def test_a_phone_panel_keeps_close_beside_the_field() -> None:
    """Close wrapped to a third row on its own; pinned to the panel's corner, the tools fit one row under the field."""
    phone = _phone_rules()
    assert 'button[name="close"]' in phone and "position: absolute" in phone
    assert "grid-template-columns: var(--target-min) minmax(0, 1fr) var(--target-min)" in phone


def test_the_options_button_is_filled_and_coloured_while_an_option_is_on() -> None:
    """The toggles are rows of one menu (the owner, 2026-12-22), so the button that opens it says one is on."""
    rule = CSS.split(".cm-search .cm-search-options > .cm-search-on {", 1)[1].split("}", 1)[0]
    assert "background: var(--accent-soft)" in rule
    assert "color: var(--accent-text)" in rule
    assert "font-weight" in rule


def test_help_names_the_panels_step_keys() -> None:
    page = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
    #: The section is one line with the rest folded (L-documents-1546), so the keys sit in its "More on this" half: read the whole section.
    para = page.split("<p>Find and replace (Ctrl+F", 1)[1].split("</details></div>", 1)[0]
    guide = (ROOT / "src/tessellate/ai/help_topics_core_tail.py").read_text(encoding="utf-8")
    for words in ("Ctrl+G", "Shift+Enter"):
        assert words in para, words
    assert "F3 or Ctrl+G next" in guide and "Shift+Enter previous" in guide
