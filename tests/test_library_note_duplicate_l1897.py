"""Source text: the copy is made in the browser through POST /entries, so the two menu rows and their one function are read here; L-general-1897, a Library note's menu has the Duplicate its Notes card menu has.

Driven on a served app: Library, Podcast ideas, Duplicate -> a second note
"# Podcast ideas (copy)", Notes opened on it; the Notes card's Manage > Duplicate
still makes its copy through the same function.
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
MENU = (JS / "entry-menu.js").read_text(encoding="utf-8")
LIBRARY = (JS / "library-render.js").read_text(encoding="utf-8")


def test_one_duplicate_function_serves_both_menus():
    assert MENU.count('apiJson("/entries", {') == 1
    assert "return fillEntryMenu.duplicate(entry);" in MENU
    assert "fillEntryMenu.duplicate({ id: item.id })" in LIBRARY


def test_the_library_row_loads_the_menu_module_first():
    row = LIBRARY[LIBRARY.index('"ph:copy Duplicate"') :][:250]
    assert 'ensureModule("entryMenu")' in row


def test_the_copy_is_marked_and_undoable():
    body = MENU[MENU.index("fillEntryMenu.duplicate = async") :][:1800]
    assert "(copy)" in body and 'pushEntryCreateUndo(copy, "Duplicated a note")' in body
