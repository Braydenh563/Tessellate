"""Source text: which menu holds a control, and the order of rows, are facts about the markup and the command table; what a control does is run in node where it can be.

One place for each board control (WHITEBOARD_PLAN, 2026-12-22).

The owner, over a picture of the board's View menu: "I think all of the menus and controls and features and abilities
on the whiteboard need a bit of an audit, expansion, and upgrade/redesign/rearrange." The look was judged in a browser
at 390, 1024, 1440 and 2000; what is held here is what each control does and that it is there once."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import frontend_text, index_html_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _src(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _look(script: str) -> dict:
    """The kit's own functions, run against a board that is a class list and a prefs table."""
    src = _src("whiteboard-hints.js")
    look = src[src.index("  function look() {") : src.index("  onSurface(\"board\", () => {\n    document.getElementById(\"wb-only-board-exit\")")]
    out = subprocess.run(
        ["node", "-e", f"""
const classes = new Set(); const log = []; const saved = {{}}; let type = "none";
const host = {{ getClientRects: () => [1], classList: {{ contains: (c) => classes.has(c), toggle: (c, on) => (on ? classes.add(c) : classes.delete(c)) }} }};
const exit = {{ hidden: true, classList: {{ toggle: (c, on) => {{ exit.hidden = on; }} }} }};
const document = {{ querySelector: () => null, getElementById: (id) => (id === "library-view-whiteboard" ? host : exit) }};
const prefs = {{ get: (k, d) => saved[k] ?? d, json: (k, d) => saved[k] ?? d, setJSON: (k, v) => {{ saved[k] = v; }} }};
const wbSelectToolRef = (t) => log.push("tool " + t); let wbPresent = null; const wbFmtState = {{}}, heard = {{}};
const window = {{ currentBoardId: null, addEventListener: (t, f) => {{ heard[t] = f; }} }}, onSurface = () => {{}};
const wbGridType = () => type, wbSetSelectValue = (id, v) => {{ type = v; }}, wbAnnounce = (t) => log.push(t);
const wbFormatClose = () => log.push("format closed"), wbInstances = {{ container: () => null }};
const toast = (t) => log.push(t), refreshBoardList = async () => log.push("list");
const openWhiteboardBoard = async (id) => log.push("open " + id), wbBinBoard = (id, bin) => log.push((bin ? "bin " : "restore ") + id);
const apiJson = async () => ({{ id: 9, title: "Copy" }}); let undo, redo;
const pushUndo = (label, back, again) => {{ undo = back; redo = again; }};
const clearWbSelection = () => log.push("nothing selected"), wbFormatOpen = () => log.push("format open");
{look}
const kit = wbFmtState.look;
(async () => {{ {script} }})();
"""],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_grid_switch_brings_back_the_last_pattern():
    got = _look("""kit.grid(); const first = type; kit.grid(); const off = type; saved["wb-grid-last"] = "lines"; kit.grid();
console.log(JSON.stringify({ first, off, last: type }));""")
    assert got == {"first": "dots", "off": "none", "last": "lines"}


def test_only_the_board_hides_everything_and_always_shows_the_way_back():
    got = _look("""kit.only(); const on = [classes.has("wb-only-board"), exit.hidden]; kit.only();
console.log(JSON.stringify({ on, off: [classes.has("wb-only-board"), exit.hidden], closed: log.includes("format closed") }));""")
    assert got == {"on": [True, False], "off": [False, True], "closed": True}
    lazy = (CSS / "board-lazy.css").read_text(encoding="utf-8") + (CSS / "library-lazy.css").read_text(encoding="utf-8")
    assert ".wb-only-board" in lazy


def test_a_board_open_to_look_at_stays_so_until_edit():
    got = _look("""window.currentBoardId = 4; kit.view(true); const on = [classes.has("wb-viewing"), exit.hidden, log.includes("tool pan"), log.includes("nothing selected")];
window.currentBoardId = 5; const other = kit.sync(); window.currentBoardId = 4; const again = kit.sync(); kit.view(false);
console.log(JSON.stringify({ on, other, again, off: [classes.has("wb-viewing"), exit.hidden, kit.sync()], kept: saved["wb-look-only"] }));""")
    assert got == {"on": [True, False, True, True], "other": False, "again": True, "off": [False, True, False], "kept": {}}


def test_a_board_open_to_look_at_hears_no_key_or_press_that_changes_it():
    got = _look("""window.currentBoardId = 4;
const try1 = (type, key, on = ".whiteboard-container", more = {}) => { let stopped = false; heard[type]({ type, key, ...more, preventDefault() {}, stopImmediatePropagation() { stopped = true; }, target: { closest: (s) => s.includes(on) } }); return stopped; };
const before = try1("keydown", "Delete"); kit.view(true);
const held = [["keydown", "Delete"], ["keydown", "Tab"], ["keydown", "n"], ["keydown", "a", ".whiteboard-container", { ctrlKey: true }], ["keydown", "Delete", "[role=menu]"], ["paste"], ["dblclick"], ["contextmenu"], ["drop"]].map((a) => try1(...a));
const heard1 = [["keydown", "ArrowLeft"], ["keydown", "+"], ["keydown", "k", ".whiteboard-container", { ctrlKey: true }], ["keydown", "n", "input"], ["keydown", "Enter", "[role=menu]"], ["contextmenu", "", ".wb-topbar"]].map((a) => try1(...a));
console.log(JSON.stringify({ before, held, heard1 }));""")
    assert got == {"before": False, "held": [True] * 9, "heard1": [False] * 6}


def test_a_board_open_to_look_at_runs_only_what_reads_it():
    commands = _src("whiteboard-commands.js")
    runs = commands[commands.index("const WB_LOOK_RUNS") : commands.index("const wbLookRefuses")]
    ids = set(re.findall(r'"([a-z0-9-]+)"', runs))
    assert ids <= set(re.findall(r'id: "([a-z0-9-]+)"', commands)), "a name in the list no command has"
    assert not {i for i in ids if re.match(r"(delete|clear|paste|cut|group|lock|undo|redo|align|insert)", i)}


def _item_link(script: str) -> list:
    """`wbItemLink.copy` and `.show`, run against a board of a text box and a frame."""
    src = _src("whiteboard-comments.js")
    body = src[src.index("  wbItemLink.copy = ") : src.index("  //: Link…: anything the app keeps")]
    out = subprocess.run(["node", "-e", f"""
const log = [], say = (...a) => log.push(a.join(" ")), wbItemLink = {{}}, historyTitles = new Map(), window = {{ currentBoardId: 12 }};
const items = {{ "object/3": {{ id: 3, kind: "text" }}, "object/4": {{ id: 4, kind: "frame" }} }}, wbFit = {{ on: true }}, wbFmtState = {{}};
let wbSelectedItem = null; const wbFindItem = (k, id) => items[k + "/" + id], wbIsMap = () => false, reducedMotionWanted = () => true;
const wbFrameTitle = () => "Phase two", wbPaintCommentMarks = {{ called: () => "Budget plan" }}, toast = (t) => say("toast", t);
const copyObjectAddress = (...a) => say("copy", ...a), wbPageGo = (id) => say("page", id), clearWbSelection = () => {{}};
const selectWbItem = (k, id) => say("pick", k, id), wbItemBBox = () => 0, wbCenterOn = () => say("centre", wbFit.on);
{body}
{script}
console.log(JSON.stringify(log));"""], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_link_to_one_item_carries_its_address_and_its_name():
    got = _item_link("""wbItemLink.copy(); wbSelectedItem = { kind: "object", id: 4 }; wbItemLink.copy(); say(historyTitles.get("board:12/object/4"));""")
    assert got == ["toast Select one item first.", "copy board 12 /object/4", "Phase two"]


def test_a_link_to_one_item_opens_at_it_and_says_when_it_is_gone():
    got = _item_link("""wbItemLink.show("object/3"); wbItemLink.show("object/4"); wbItemLink.show("object/9");
wbFmtState.look = { looking: () => true }; wbItemLink.show("object/3");""")
    #: The fit is off first, or the board just opened is fitted again over the view. A board open to look at picks nothing.
    assert got == ["pick object 3", "centre false", "page 4", "toast What this links to is no longer on the board.", "centre false"]


def test_a_copy_of_the_open_board_undoes_to_the_bin_and_redoes_out_of_it():
    got = _look("""window.currentBoardId = 4; await kit.duplicate(); undo(); redo(); console.log(JSON.stringify(log.filter((l) => /^(open|bin|restore)/.test(l))));""")
    assert got == ["open 9", "bin 9", "restore 9"]


def test_the_gallerys_copy_undoes_the_same_way():
    """Undo and redo were swapped: undoing a copy restored a board that was not binned, and did nothing."""
    rule = re.search(r"pushUndo\(`Copied “\$\{board\.title\}”`, (.*)\);", _src("boards-gallery.js")).group(1)
    assert rule == "() => wbBinBoard(copy.id, true), () => wbBinBoard(copy.id, false)"
    bin_board = frontend_text("whiteboard.js") + _src("boards-gallery.js")
    assert re.search(r"function wbBinBoard\(\w+, \w+", bin_board)


def test_no_board_control_is_in_two_menus():
    """Zoom, Present, Find, Outline and the library each had a second copy in View."""
    html = index_html_text()
    for ident in ("wb-panel-search", "wb-panel-outline", "wb-panel-library", "wb-zoom-actual"):
        assert f'id="{ident}"' not in html, ident
    bar = html[html.index('id="wb-insert-menu"') : html.index('id="wb-present-menu"')]
    commands = re.findall(r'data-wb-cmd="([\w-]+)"', bar)
    assert sorted({c for c in commands if commands.count(c) > 1}) == []


def test_a_reference_card_is_a_plain_card_on_a_board():
    """The owner's picture: a blue outline and a 4px side stripe, which on a map say a topic's branch and on a board
    said nothing."""
    assert 'el.classed("wb-ref-card", d.kind !== "topic" && !wbIsMap())' in _src("whiteboard-map-node.js")
    rule = (CSS / "board-lazy.css").read_text(encoding="utf-8")
    rule = rule[rule.index('.wb-map-node.wb-ref-card:not([data-shape="none"]) {') :]
    assert "border: 1px solid var(--border);" in rule[: rule.index("}")]


def test_the_format_panel_is_as_tall_as_what_it_holds():
    """A map's settings left 80px of empty card above the grip at the panel's foot."""
    css = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.wb-format {") :]
    rule = rule[: rule.index("}")]
    assert "max-height: calc(100% - 0.5rem - var(--wb-h-topbar) - 2 * var(--space-3) - var(--space-2) - var(--wb-h-tools));" in rule
    assert "  height:" not in rule and "bottom:" not in rule


def test_a_previews_words_are_inked_for_the_block_they_stand_on():
    """In dark mode the words were the theme's light ink on a yellow sticky: a later rule of the same weight won."""
    themes = (CSS / "05-sidebars-themes.css").read_text(encoding="utf-8")
    for side in ("light", "dark"):
        assert f".board-minimap-label.board-minimap-label-{side} {{" in themes


def test_the_canvas_menus_are_grouped_and_show_their_keys():
    """Right-click on empty canvas: nine rows in one flat list, their keys only in the hover title."""
    src = _src("whiteboard-pointer.js")
    helper = src[src.index('function wbCanvasMenuRow(group, label, title, run, keys = "")') :][:200]
    assert "keys: keys && chordLabel(keys)" in helper
    for name in ("openMapCanvasMenu", "openBoardCanvasMenu"):
        body = src[src.index(f"const {name} = (") :]
        body = body[: body.index("openMenuAtPoint(items")]
        assert "makeMenuItem(" not in body, name
        groups = re.findall(r'wbCanvasMenuRow\(\s*"([\w-]+)"', body)
        runs = [g for i, g in enumerate(groups) if i == 0 or groups[i - 1] != g]
        assert len(set(groups)) >= 3, groups
        assert name != "openBoardCanvasMenu" or [r for r in runs if not r.startswith("lock")] == ["paste", "add", "view", "look"]
        #: A map's settings open at its own look (MINDMAP_PLAN 12.6), a board's at its background and page.
        assert ("wbMapThemeDialog()" if name == "openMapCanvasMenu" else "wbFmtState.look.settings()") in body


def test_a_board_style_swatch_keeps_its_colours_under_the_pointer():
    css = (CSS / "library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".wb-board-style-list .wb-board-style-btn:is(:hover, :active, :focus-visible) {") :]
    assert "background: var(--swatch);" in rule[: rule.index("}")]


def test_a_frame_wears_the_docks_icon_everywhere():
    """Frame-corners is Fit everything: the Insert menu, Layers and the right-click menu drew a frame with it too."""
    for name in ("whiteboard-commands.js", "whiteboard-pointer.js", "whiteboard-draw-more.js", "whiteboard-library-layers.js"):
        for line in _src(name).splitlines():
            if "frame-corners" in line and re.search(r'insert-frame|find-in-frame|export-frame|Add a frame|wbFrameTitle|frame: "ph-', line):
                raise AssertionError(f"{name}: {line.strip()[:100]}")


def test_every_named_section_of_the_topic_menu_has_an_icon():
    src = _src("whiteboard-ctxmenu.js")
    table = src[src.index("const WB_MAP_GROUP_LABELS = {") :]
    table = table[: table.index("};")]
    for name in re.findall(r'subItem\("(\w+)"', src):
        assert re.search(rf"\b{name}: \"ph:", table), name


#: A board's Guide topics whose "Arrange, ..." is not the board menu: Format's own Arrange tab, a sentence's list.
_NOT_A_MENU_PATH = ("Edit, Arrange", "Insert, Edit", "Arrange, View", "Arrange, Ctrl")


def _menu_rows() -> dict[str, list[str]]:
    html = re.sub(r"<!--.*?-->", "", (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8"), flags=re.S)
    out = {}
    for menu in ("insert", "edit", "arrange", "view", "board", "present"):
        start = html.rindex("<div", 0, html.index(f'id="wb-{menu}-menu"'))
        depth = 0
        for tag in re.finditer(r"<(/?)div\b", html[start:]):
            depth += -1 if tag.group(1) else 1
            if not depth:
                break
        part = html[start : start + tag.end()]
        rows = re.findall(r'data-wb-submenu="ph:\S+ ([^"]*)"|<span[^>]*>([^<]+)</span>|</i>\s*([^<\s][^<]*)<', part)
        out[menu.capitalize()] = [_plain("".join(r)) for r in rows if _plain("".join(r))]
    return out


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("&amp;", "and")).split())


def test_the_guide_names_only_rows_the_board_menus_have():
    """Seven topics sent a reader to rows that had moved ("View, Zoom to the selection") or never were there
    ("Edit, Replay the pen drawing"): what follows a menu's name is one of its rows, or the start of one."""
    from tessellate.ai.help_chat import HELP_TOPICS

    menus = _menu_rows()
    lost = []
    for topic in HELP_TOPICS:
        if not topic["id"].startswith(("board", "whiteboard", "mind-map")):
            continue
        for path in re.finditer(r"(?<!Format, )\b(Insert|Edit|Arrange|View|Board|Present), ([A-Z][^,.;:()\n]+)", topic["body"]):
            if path.group(0).startswith(_NOT_A_MENU_PATH):
                continue
            said = _plain(path.group(2)) + " "
            if not any(said.startswith(row + " ") or (row + " ").startswith(said) for row in menus[path.group(1)]):
                lost.append(f"{topic['id']}: {path.group(0)[:60]}")
    assert not lost, lost


def test_the_item_menu_takes_the_keys_while_it_is_open():
    """Shift+F10 opened it with the focus still on the canvas: Down moved the shape 1px and no row was ever reached."""
    menu = _src("whiteboard-ctxmenu.js")
    opened = menu[menu.index("function wbOpenContextMenuFor(") :]
    assert 'menu.querySelector(".menu-item")?.focus(' in opened[: opened.index("\n  }\n")]
    assert 'addEventListener("keydown", wbInitMenus.keys)' in menu
    keys = _src("whiteboard-menus.js")
    keys = keys[keys.index("function wbCtxMenuKeys(") :]
    keys = keys[: keys.index("\n  }\n")]
    assert "ArrowDown" in keys and "event.stopPropagation()" in keys
    closed = menu[menu.index("function wbCloseContextMenu(") :]
    assert '$("whiteboard-container")?.focus(' in closed[: closed.index("\n  }\n")]


def test_every_item_has_lock_in_the_same_place_and_the_edit_menus_order():
    menu = _src("whiteboard-ctxmenu.js")
    arrange = menu[menu.index('subItem("Arrange"') :]
    for once in ('"lock"', '"group"', '"ungroup"'):
        assert once not in arrange[: arrange.index("});")] and once in menu, once
    assert menu.index('["cut", ') < menu.index('["copy", ') < menu.index('["duplicate", ')


def test_undo_and_redo_in_the_edit_menu_follow_the_buttons():
    commands = _src("whiteboard-commands.js")
    assert 'id: "undo", needs: "undoable"' in commands and 'id: "redo", needs: "redoable"' in commands
    assert '!document.getElementById("wb-undo")?.disabled' in commands


def test_one_name_for_each_connector_tool():
    """The dock said "Straight link", Insert "Connector", the hint and Ctrl+K "curved connector"."""
    everywhere = index_html_text() + _src("whiteboard-map-radial.js") + _src("whiteboard-commands.js")
    for old in ("Straight link", "Curved link (", "Connect two things"):
        assert old not in everywhere, old
    assert 'label: "Straight connector", keys: "C"' in everywhere


def test_the_phones_sheet_files_every_command_once():
    """110 flat rows and 6,270px at 390. Every command is a lead row or in a section, by name or by group."""
    commands = _src("whiteboard-commands.js")
    table = dict(re.findall(r'\{ id: "([\w-]+)",(?: needs: "\w+",)? group: "([^"]+)"', commands))
    block = commands[commands.index("const WB_MORE_LEAD") : commands.index("function wbMoreFolder(")]
    lead = re.findall(r'"([\w-]+)"', block[: block.index("];")])
    named = [i for m in re.findall(r"ids: \[([^\]]*)\]", block) for i in re.findall(r'"([\w-]+)"', m)]
    assert len(named) == len(set(named)), "a command in two sections"
    assert [i for i in lead + named if i not in table] == []
    groups = {g for m in re.findall(r"groups: \[([^\]]*)\]", block) for g in re.findall(r'"([^"]+)"', m)}
    assert set(table.values()) <= groups
    sync = commands[commands.index("function wbSyncMoreMenu(") :]
    assert "(!applies && !searching)" in sync[: sync.index("\n  }\n")]


def test_the_page_behind_a_presentation_takes_no_focus():
    present = _src("whiteboard-present.js")
    assert "wbPresentAlone(host);" in present and "el.inert = true;" in present
    stop = present[present.index("function wbStopPresenting(") :]
    assert "el.inert = false" in stop[: stop.index("\n  }\n")]


def test_the_sidebar_button_says_whether_it_is_open():
    assert re.search(r'id="wb-add-note"[^>]*aria-pressed="false"', index_html_text())
    assert 'setAttribute("aria-pressed", String(on))' in _src("whiteboard-library-state.js")


def _run(script: str) -> dict:
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _fn(name: str, start: str) -> str:
    """One function of a wrapped script, whole."""
    src = _src(name)
    at = src.index(start)
    return src[at : re.compile(r"\n  \};?\n").search(src, at).end()]


def test_an_open_outline_gives_way_when_a_board_opens():
    """A map's outline stayed beside the next board: the tab was changed in the store and the panel was not."""
    got = _run("""
const log = []; let state = { tab: "outline" }, hidden = false;
const WB_SIDE_TABS_BY_KIND = { map: ["library", "map", "outline"], board: ["library", "notes", "layers", "pages"] };
const document = { querySelectorAll: () => [], getElementById: () => ({ classList: { contains: () => hidden } }) };
const wbIsMap = () => false, wbSideState = () => state, wbSaveSideState = (s) => { state = s; }, kit = {}, wbOutlineSync = () => {};
const window = { wbOpenSidebar: (tab, o) => log.push([tab, o.focus]), wbRenderLibrary: () => log.push("drawn") };
""" + _fn("whiteboard-library-state.js", "  function wbSyncSidebarKind(") + """
wbSyncSidebarKind(); wbSyncSidebarKind(); hidden = true; state = { tab: "map" }; wbSyncSidebarKind();
console.log(JSON.stringify({ log, tab: state.tab }));""")
    assert got == {"log": [["library", False], "drawn"], "tab": "library"}


def test_locking_a_sweep_locks_the_connectors_inside_it():
    """A sweep picks the shapes; the lines between them stayed loose, while Select all then Lock held them."""
    got = _run("""
const link = (id, a, b) => ({ id, link: { sourceKind: "object", sourceId: a, targetKind: "object", targetId: b } });
const wbState = { sketches: [link(1, 1, 2), link(2, 2, 3), link(3, 1, null), link(6, null, null), { id: 4 }, link(5, 2, 1)] };
const wbIsLinkSketch = (s) => Boolean(s.link), wbLinkData = (s) => s.link, wbMultiKey = (k, i) => `${k}:${i}`;
""" + _fn("whiteboard-locks.js", "  function wbLinksWithin(") + """
console.log(JSON.stringify(wbLinksWithin(["object:1", "object:2", "sketch:5"]).map(([k, s]) => [k, s.id])));""")
    assert got == [["sketch", 1], ["sketch", 3]]
    assert "[...entries, ...wbLinksWithin(keys)]" in _src("whiteboard-locks.js")


def test_a_connector_waits_for_the_box_it_joins():
    """Coming back to a board drew its lines before its boxes, from sizes nothing had yet: one was 76px out."""
    render = _src("whiteboard.js")
    assert render.index("renderWbObjects(canvas, stackRank)") < render.index("parts.wbSettleLinks(late")


def test_show_after_a_save_goes_to_the_saved_tile():
    library = _src("whiteboard-library.js")
    assert '"Show it", () => wbLibReveal(made)' in library
    reveal = _fn("whiteboard-library.js", "  async function wbLibReveal(")
    assert "`lib:${made.library_id}`, true" in reveal and "flashRevealed(tile)" in reveal


def test_one_item_is_offered_its_own_name_for_the_library():
    got = _run("""
let wbSelectedItem = { kind: "sketch", id: 3 }; const wbFindItem = () => ({ id: 3 }), wbItemSpokenName = () => "Rectangle";
""" + _fn("whiteboard-library.js", "  function wbLibOneName(") + """
const one = wbLibOneName({}); wbSelectedItem = null; console.log(JSON.stringify([one, wbLibOneName({}), wbLibOneName(null)]));""")
    assert got == ["Rectangle", "", ""]


def test_a_boards_reference_card_has_no_topic_buttons():
    #: Source text: the one door the buttons are made through asks for a map first.
    assert 'if (node.classList.contains("wb-map-node") && wbIsMap()) this.part(node, "actions");' in _src("whiteboard-map-theme.js")


def test_a_finger_can_pick_several():
    """Nothing on a phone said how: Shift+click has no key there, and a hold then drag was found by nobody."""
    got = _run("""
const wbMultiSelection = new Set(), wbAddGate = { picking: false }, log = []; let wbSelectedItem = { kind: "object", id: 1 };
const wbMultiKey = (k, i) => `${k}:${i}`, wbApplySelectionHighlight = () => {}, toast = (t) => log.push(t);
""" + _fn("whiteboard-groups.js", "  wbAddGate.pickMore = ") + _fn("whiteboard-bar.js", "  function wbHandleItemClick(") + """
wbAddGate.pickMore(); const tap = (id) => wbHandleItemClick("object", id, { type: "click", shiftKey: false });
tap(2); tap(3); tap(2); console.log(JSON.stringify([...wbMultiSelection]));""")
    assert got == ["object:1", "object:3"]
    assert "wbAddGate.picking = false" in _fn("whiteboard-bar.js", "  function clearWbSelection(")
    assert 'wbCommandMenuRow("select-more")' in _src("whiteboard-ctxmenu.js")
