"""The Board menu's action rows close the menu when they are pressed.

Its `wb-menu-item` rows close it through the delegated listener in
`whiteboard.js`; the six action rows drawn as `ghost small` buttons inside a
`.wb-menu-row` (Export, Clear, Add to a note, Map to document, Copy app link,
Delete) did not, so the menu stood open over what they opened. At 390 wide the
menu (z-index 1020, fixed) covers the middle of the dialog or the note picker
(z-index 1010) the row had just opened, and the picker's first row could not be
pressed: Playwright reported the menu "intercepts pointer events"
(`scratchpad/ui-sweeps/noteobject.js`, W=390 PHONE=1). Rename and New board were
fixed the same way by taking the `wb-menu-item` class (see the listener's own
comment); these rows are a label and a button, so they carry `data-wb-closes`.
"""
from tests._app_js import frontend_text
import re
from pathlib import Path

from tests._app_js import index_html_text

ROOT = Path(__file__).resolve().parents[1]
INDEX = index_html_text()
WHITEBOARD = frontend_text("whiteboard.js")

#: Rows that do something once and are done with the menu. A switch or a
#: stepper in the same menu (grid size, the panels) must stay open, so this is
#: a list and not "every button in a row".
ACTION_ROWS = (
    "wb-export",
    "wb-clear-board",
    "wb-add-to-note",
    "wb-map-to-doc",
    "wb-board-to-doc",
    "wb-copy-link",
    "wb-delete-board",
)


def _button(button_id: str) -> str:
    match = re.search(rf'<button[^>]*\bid="{button_id}"[^>]*>', INDEX)
    assert match, f"#{button_id} is not in index.html"
    return match.group(0)


def test_every_action_row_in_the_board_menu_says_it_closes_the_menu():
    for button_id in ACTION_ROWS:
        assert "data-wb-closes" in _button(button_id), f"#{button_id} leaves the Board menu open behind what it opens"


def test_the_delegated_listener_closes_the_menu_for_those_rows():
    listener = re.search(r'const item = e\.target\.closest\("([^"]+)"\)', WHITEBOARD)
    assert listener, "the Board menu's delegated click listener moved"
    assert ".wb-board-menu [data-wb-closes]" in listener.group(1)


# The Board and View menus: section heads, plain icon rows, delete last and red; the View menu in two columns (INBOX 793).


def _menu(html: str, menu_id: str) -> str:
    start = html.index(f'<div id="{menu_id}"')
    return html[start : html.index('<input type="file" id="wb-bg-image-input"', start) if menu_id == "wb-view-menu" else html.index('<span class="wb-topbar-divider"', start)]


def test_the_board_menu_is_section_heads_and_plain_icon_rows_with_delete_last_and_red():
    """INBOX 793: no "label ... action" rows ("This board itself ... Delete")."""
    html = index_html_text()
    menu = _menu(html, "wb-board-menu")
    assert "wb-menu-row" not in menu and "wb-panel-danger" not in menu
    heads = re.findall(r'wb-panel-group-label">([^<]+)<', menu)
    assert heads == ["Boards", "This board", "Help", "Remove"]
    for button_id in ("wb-export", "wb-board-kind", "wb-add-to-note", "wb-map-to-doc",
    "wb-board-to-doc", "wb-map-study", "wb-copy-link", "wb-clear-board", "wb-delete-board"):
        assert re.search(rf'<button id="{button_id}"[^>]*class="wb-menu-item', menu), button_id
    rows = re.findall(r'<button[^>]*id="(wb-[a-z-]+)"[^>]*>', menu)
    assert rows[-1] == "wb-delete-board", "what destroys is last"
    assert menu.count("wb-menu-danger") == 2


def test_the_view_menu_is_three_columns_of_named_groups():
    """Design pass 2026-12-22 moved the intent: with no heads and Zoom starting 10px
    below its neighbours the menu read as three unaligned lists (a board and a map even
    swapped Canvas and Map). Each column is now a real one and every group is named;
    `mapviewmenu.js` still holds the height to 450."""
    menu = _menu(index_html_text(), "wb-view-menu")
    assert 'class="wb-board-menu wb-menu-cols hidden"' in menu
    columns = menu.split('<div class="wb-menu-col">')[1:]
    named = [re.findall(r'role="group" aria-label="([^"]+)"', column) for column in columns]
    assert named == [["Panels"], ["Canvas", "Zoom"], ["Shapes", "Present", "Map"]]
    assert re.findall(r'wb-panel-group-label">([^<]+)<', menu) == [name for column in named for name in column]
    for name in ("Shapes", "Present"):
        assert f'aria-label="{name}" data-wb-surface="board"' in menu, "a map never shows a head over no rows"
    board = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    assert ".wb-board-menu.wb-menu-cols {\n  display: grid;\n  grid-template-columns: repeat(3," in board
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert ".wb-board-menu .wb-menu-item,\n.wb-board-menu .wb-menu-row {\n  min-height: max(2.25rem, var(--target-min));" in lazy
    assert ".wb-board-menu .wb-menu-item.wb-menu-danger" in lazy


def test_every_board_export_is_in_one_place():
    """PlantUML and the board configuration sat under Insert, Diagram: an export is not a thing to insert."""
    html = index_html_text()
    share = html[html.index('data-wb-submenu-title="Share and export"') :].split("</div>", 1)[0]
    for command in ("export-plantuml", "export-board-config", "import-board-config"):
        assert f'data-wb-cmd="{command}"' in share and html.count(f'data-wb-cmd="{command}"') == 1
