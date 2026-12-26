"""Every board action has one name, one key and one row in one table.

The features audit (2026-10-05, FEAT-07, FEAT-11, FEAT-19 and section 9.2):
the same z-order action had three names on three surfaces, Group and Lock
were missing from the Arrange menu, and nothing on a board could be found by
typing its name. `WB_COMMANDS` (frontend/js/whiteboard-commands.js) is the
table; the menus' rows name a command with `data-wb-cmd`, and this lint
holds each row's words and key to the table's, so renaming a control renames
it everywhere (standing order 13).
"""

from tests._app_js import frontend_text
from tests._help_text import help_chat_text
import re
from pathlib import Path
from tests._app_js import index_html_text
from tessellate.core import names

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = frontend_text("whiteboard-commands.js")
INDEX = index_html_text()
APP = (ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
BOARD = frontend_text("whiteboard.js")


def _table() -> dict:
    #: `appName.live` fills a row's `{name:key}` when it is read, so the rows are read with the plain names.
    start = COMMANDS.index("const WB_COMMANDS = appName.live([")
    block = names.fill(COMMANDS[start : COMMANDS.index("\n]);\n", start)])
    rows = {}
    for line in block.splitlines():
        found = re.search(r'\{ id: "([\w-]+)"', line)
        if not found:
            continue
        label = re.search(r'label: "([^"]+)"', line).group(1)
        menu = re.search(r'menu: "([^"]+)"', line)
        #: Undo and Redo are the app's own two, which can be rebound: their rows read the binding.
        bound = re.search(r"get keys\(\) \{ return shortcuts\.(\w+)\.keys; \}", line)
        keys = f"data-keys={bound.group(1)}" if bound else re.search(r'keys: "([^"]*)"', line).group(1).replace("\\\\", "\\")
        rows[found.group(1)] = {"label": label, "menu": menu.group(1) if menu else label, "keys": keys}
    return rows


def test_the_table_reads() -> None:
    assert len(_table()) >= 40, "the palette is meant to list at least forty board commands"


def test_every_menu_row_says_what_its_command_says() -> None:
    table = _table()
    rows = re.findall(r'<button[^>]*data-wb-cmd="([\w-]+)"[^>]*>(.*?)</button>', INDEX)
    assert len(rows) >= 25, "the Edit and Arrange menus' rows have moved"
    wrong = []
    for command, inner in rows:
        assert command in table, f"data-wb-cmd={command!r} is not in WB_COMMANDS"
        words = re.search(r'<span(?: data-say="[^"]+")?>([^<]+)</span>', inner).group(1)
        key = re.search(r"<kbd>([^<]+)</kbd>", inner) or re.search(r'<kbd (data-keys)="(\w+)"></kbd>', inner)
        said = "" if not key else key.group(1) if key.re.groups == 1 else f"data-keys={key.group(2)}"
        if words != table[command]["menu"]:
            wrong.append(f"{command}: the row says {words!r}, the table {table[command]['menu']!r}")
        if said != table[command]["keys"]:
            wrong.append(f"{command}: the row's key {said!r}, the table's {table[command]['keys']!r}")
    assert not wrong, "\n".join(wrong)


def test_the_arrange_menu_has_what_arranging_means() -> None:
    arrange = INDEX[INDEX.index('id="wb-arrange-menu"') :]
    arrange = arrange[: arrange.index('<div class="wb-board-menu-wrap">')]
    for command in ("group", "ungroup", "lock", "same-width", "same-height", "order-forward", "order-front"):
        assert f'data-wb-cmd="{command}"' in arrange, command


def test_the_bundle_loads_the_table_after_the_board() -> None:
    #: The `boards` bundle (lazy-entries.js) since D22, 2026-11-11; the whiteboard files were `library`'s in app.js.
    entries = (ROOT / "frontend" / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    library = entries[entries.index("  boards: [") : entries.index("],", entries.index("  boards: ["))]
    assert library.index("/js/whiteboard.js") < library.index("/js/whiteboard-commands.js")


def test_the_palette_and_the_sheet_read_the_table() -> None:
    panes = (ROOT / "frontend" / "js" / "settings-panes.js").read_text(encoding="utf-8") + (ROOT / "frontend" / "js" / "app-features.js").read_text(encoding="utf-8")
    wiring = frontend_text("reveal-targets.js")
    assert "wbPaletteCommands()" in panes
    assert "renderWbShortcutSheet(" in wiring
    assert 'id="shortcut-list-whiteboard"' in INDEX


def test_menu_rows_run_through_the_table() -> None:
    assert "wbRunCommand(item.dataset.wbCmd)" in BOARD


def test_a_map_folds_to_a_level_from_the_keys_the_table_and_the_sheet():
    """The features audit, Phase D: fold-to-level (Alt+1 to 9). One function
    (`wbMapFoldToLevel`), one Undo step (`WB_RECORDED`), reached by Alt and a
    digit on a map, by three palette rows and by the keys sheet's row.
    bm1005-mapmulti.js check 5: Alt+1 1 topic shown, Alt+2 5, Alt+3 all 6,
    one Ctrl+Z puts the folds back; 1440 light and 390 dark."""
    board = frontend_text("whiteboard.js")
    mapjs = frontend_text("whiteboard-map.js") + frontend_text("whiteboard-map-record.js")  # L-whiteboard-49: the Undo-recorded commands moved to whiteboard-map-record.js
    assert "async function wbMapFoldToLevel(level)" in mapjs
    assert '"wbMapFoldToLevel"' in board[board.index("const WB_RECORDED = [") :][:900]
    assert "/^Digit[1-9]$/.test(e.code) && wbIsMap()" in board
    for n in (1, 2, 3):
        assert f'keys: "Alt+{n}", surface: "map", run: () => wbMapFoldToLevel({n})' in COMMANDS
    assert 'keys: ["Alt+1 to 9"]' in COMMANDS
    help_text = help_chat_text()
    assert "Alt+1 to Alt+9 show that many levels" in help_text


def test_the_narrow_menu_uses_the_desktop_words_the_guide_names() -> None:
    """Source text: the Guide names Keys and controls, Export, Clear everything on it and Copy app link; at 390 the More menu showed the long palette labels instead (L439)."""
    table = _table()
    more = COMMANDS[COMMANDS.index("function wbInitMoreMenu") :]
    #: The whole function, not its first 900 characters: the base's Rack row and group notes grew its head.
    #: `says` is the row's menu words, else its label (`appName.live`, names.js).
    assert "${command.icon} ${command.says}`" in more[: more.index("\n}\n")]
    assert "row.says = row.menu || row.label;" in (ROOT / "frontend" / "js" / "names.js").read_text(encoding="utf-8")
    for command, words in (("clear", "Clear everything on it"), ("export", "Export…"), ("add-to-note", "Add to a note…"), ("delete-board", "Delete this board")):
        assert table[command]["menu"] == words, command
    assert "Write this map as a document" not in (ROOT / "frontend" / "js" / "whiteboard-map.js").read_text(encoding="utf-8")

def test_the_more_sheet_takes_the_one_filter_field_and_keeps_rules_honest():
    """L367: a map's More sheet is 59 to 62 rows at 390 px. It uses
    `listFilter` (DESIGN.md's long-list recipe), clears it on every open, and
    the separator sync skips the field and its empty note."""
    body = COMMANDS[COMMANDS.index("function wbInitMoreMenu(") :]
    body = body[: body.index("\n}\n")]
    assert 'listFilter(menu, { label: "Filter commands", inside: true' in body
    assert 'filter.input.value = "";' in body and "wbSyncMoreMenu(menu, searching);" in body  # searching shows every row (2026-12-22)
    sync = COMMANDS[COMMANDS.index("function wbSyncMoreMenu(") :]
    sync = sync[: sync.index("\n}\n")]
    assert '"list-filter"' in sync and '"list-filter-empty"' in sync
