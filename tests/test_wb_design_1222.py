"""Source text: the look itself was judged in a browser; what is held here is the markup, tables and rules it rests on.

The board's design pass of 2026-12-22 (the owner: "so many things that just feel off")."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CSS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css"))
)
MENU_JS = (ROOT / "frontend" / "js" / "whiteboard-ctxmenu.js").read_text(encoding="utf-8")


def _menu() -> str:
    start = MENU_JS.index("function wbBuildContextMenu(")
    return MENU_JS[start : MENU_JS.index("\n  function wbKeepMenuBesideBar(", start)]


def test_every_plain_row_of_the_selection_menu_has_an_icon():
    """Copy, Cut, Comment, Link and Delete were bare words under grouped rows
    with icons, so the menu's words started in two columns."""
    body = _menu()
    labels = re.findall(r'\bitem\((?:[^"`,]*\? )?["`]([^"`]+)', body)
    assert labels
    bare = [label for label in labels if not label.startswith(("ph:", "${"))]
    assert not bare, bare


def test_delete_ends_the_selection_menu_apart_and_in_the_danger_style():
    body = _menu()
    tail = body[body.rindex("ph:trash Delete") - 60 :]
    assert "rule();" in tail
    assert '"Del").classList.add("menu-danger")' in tail


def test_a_text_box_shows_its_edge_only_when_it_is_being_used():
    """A dashed box round every heading made a finished board read as a form:
    the edge is for finding an empty box or the one in hand."""
    rest = re.search(r"\n\.wb-object-text \{([^}]*)\}", CSS)
    assert rest and "dashed transparent" in rest.group(1)
    assert re.search(
        r"\.wb-object-text:is\(:hover, :focus-visible, \.wb-selected, \.wb-text-editing, :has\(> \.wb-text-content:empty\)\)",
        CSS,
    )


def _js(name: str) -> str:
    return (ROOT / "frontend" / "js" / name).read_text(encoding="utf-8")


def test_what_an_item_is_for_leads_its_bar_in_words():
    """A picture, table, frame, note or file card's bar was two bare arrows,
    Duplicate and Delete: nothing on it said what the thing could do."""
    shapes, commands = _js("whiteboard-shapes.js"), _js("whiteboard-commands.js")
    for kind in ("image", "table", "frame", "reference", "note"):
        row = re.search(rf"\n  {kind}: \{{ bar: \[\"acts\"\], acts: \[([^\]]+)\]", shapes)
        assert row, kind
        for command in re.findall(r'"([\w-]+)"', row.group(1)):
            entry = re.search(rf'\{{ id: "{command}".*?keys:', commands)
            assert entry and re.search(r'bar: "ph:[\w-]+ \w', entry.group(0)), command


def test_order_is_in_words_and_aligning_is_one_menu():
    html = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    bar = html[html.index('id="wb-context"') : html.index('id="wb-map-strip"')]
    assert "wb-selbar-forward" not in bar and "wb-selbar-back" not in bar
    order = bar[bar.index('data-wb-ctx="more-order"') :]
    for command in ("order-front", "order-forward", "order-backward", "order-back"):
        assert f'data-wb-cmd="{command}"' in order
    menu = bar[bar.index('id="wb-align-menu"') :]
    for button in ("wb-align-left", "wb-align-bottom", "wb-distribute-h", "wb-same-height"):
        assert f'id="{button}"' in menu


def test_an_empty_board_says_so_with_the_recipe_and_one_filled_action():
    """The card had no icon and two equal buttons, neither of which began a
    board (keys, and a switch for the card), beside a filled Present."""
    html = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    card = html[html.index('id="wb-empty-hint"') : html.index('id="wb-empty-cue"')]
    assert 'class="empty-state"' in card and "empty-icon" in card and "empty-title" in card
    filled = re.findall(r'<button id="([\w-]+)" class="small"', card)
    assert filled == ["wb-empty-hint-sticky"]
    assert re.search(r'id="wb-map-empty-add" class="small"', html)
    assert '["wb-present-btn", "wb-present-more"]) document.getElementById(id)?.classList.toggle("ghost", wbBoardHolds === 0)' in _js(
        "whiteboard-render-more.js"
    )


def test_the_select_hint_waits_for_something_to_select():
    hints = _js("whiteboard-hints.js")
    guard = hints.index('if (tool === "select" && !(wbState.nodes')
    assert guard < hints.index('prefs.set(key, "seen")')


def test_a_selected_topic_shows_the_grips_of_its_own_line_only():
    """A hub with six branches drew twenty-one circles round itself."""
    js = _js("whiteboard-map-waypoints.js")
    body = js[js.index("function wbSyncMapEdgeHandles()") :]
    assert 'if (key.slice(key.indexOf(":") + 1) !== id) continue;' in body[:900]


def test_the_topic_bar_is_one_row_on_a_phone():
    """It was a pill of two rows of three; a bar a finger uses is one line."""
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    block = lazy[lazy.index("/* The map's topic bar is one row on a phone too") :]
    block = block[: block.index(".stepper-unit")]
    assert "flex-wrap: nowrap;" in block and ".wb-word-rest" in block
    assert "wb-map-size-sign" in _js("whiteboard-map-strip.js")


def test_a_layer_row_shows_the_name_and_leaves_the_kind_to_its_icon():
    """ "Connector from Diamond to ..." and "Topic: shot-list.csv" were cut or wrong in a 250px panel."""
    js = _js("whiteboard-library-layers.js")
    assert 'const wbLayerShown = (name) => name.replace(WB_LAYER_KIND_WORDS, "");' in js
    assert "name.title = row.name;" in js and 'li.setAttribute("aria-label", `${row.name}' in js, (
        "the full name is still said"
    )
    assert "if (WB_MAP_REFERENCE_KINDS.has(item.kind)) return WB_MAP_ICONS[item.kind];" in js
    assert 'smallButton("ph:plus New layer"' in js


def test_the_sidebars_help_is_behind_a_question_mark_in_its_head():
    """Three lines of keys sat over the foot of the Library, Layers, Pages and Outline lists for good."""
    html = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    head = html[html.index('<div class="wb-sidebar-head">') : html.index('id="wb-sidebar-close"')]
    for tab, body in (
        ("library", "wb-lib-keys"),
        ("layers", "wb-layers-keys"),
        ("pages", "wb-pages-keys"),
        ("outline", "wb-outline-keys"),
    ):
        assert f'data-side-only="{tab}" data-help-for="{body}"' in head
        assert f'<div class="help-body hidden" id="{body}" role="dialog"' in html


def test_a_slide_stands_alone_and_shows_its_cards_whole():
    """At 1440 the next frame was on screen beside the slide, as bright as it. Measured after: a 10% ghost."""
    notes = _js("whiteboard-present-notes.js")
    assert "Object.assign(wbStartPresenting, { stage: notesStage, slide: notesSlide });" in notes
    show = _js("whiteboard-present.js")
    assert "wbStartPresenting.stage(steps[at].frameId == null ? null : box);" in show, (
        "a map's branch has no edge"
    )
    assert (
        "wbStartPresenting.stage(null);" in show[show.index("function wbStopPresenting()") :][:400]
    )
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".wb-present-stage {") :].split("}")[0]
    assert "color-mix(in srgb, currentColor 90%" in rule and "pointer-events: none" in rule


def test_a_slide_grows_for_a_card_over_its_edge_but_not_for_a_line_to_the_next_frame():
    """The two note cards of the seeded board hang 60 units under their frame: the stage cut their last line."""
    js = _js("whiteboard-present-notes.js")
    fn = js[js.index("  function notesSlide(frame)") :]
    fn = fn[: fn.index("\n  }\n") + 5]
    script = (
        'const WB_LIST_BY_KIND = { node: "nodes", object: "objects" }; const wbHiddenOnBoard = () => false;'
        "const wbItemBBox = (kind, i) => ({ minX: i.x, minY: i.y, maxX: i.x + i.w, maxY: i.y + i.h });"
        "const wbState = { nodes: [{ x: 10, y: 250, w: 100, h: 90 }, { x: 390, y: 0, w: 200, h: 20 }],"
        " objects: [{ kind: 'frame', x: 0, y: 0, w: 400, h: 300 }, { kind: 'text', x: -500, y: 10, w: 1200, h: 20 }] };"
        + fn
        + "console.log(JSON.stringify(notesSlide({ x: 0, y: 0, width: 400, height: 300 })));"
    )
    out = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True, timeout=30
    )
    assert json.loads(out.stdout) == {"x": 0, "y": -28, "w": 400, "h": 368}


def test_a_phone_gives_the_board_its_width():
    """At 390: the zoom cluster was 293px wide, Fit drew a 1,480-unit board at 17%, a name broke in two."""
    css = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    phone = css[css.index("  .wb-map-first-hint {\n    display: none;") :][:900]
    assert re.search(r"#wb-zoom-out,\s*#wb-zoom-in \{\s*display: none;", phone)
    assert re.search(r"#wb-board-select \+ \.select-opener > \.ph:first-child \{\s*display: none;", phone)
    # What the two buttons did stays reachable without a pinch: the level's own list.
    assert "presets: [25, 50, 75, 100, 150, 200, 400" in _js("whiteboard-view.js")
    assert "padding ??= wbMapFrameScales(container).pad;" in _js("whiteboard-groups.js")


def test_every_refused_command_says_what_it_needs():
    """Crop with nothing selected said "That is not on a mind map." on a board: 18 needs had no sentence."""
    js = _js("whiteboard-commands.js")
    why = js[js.index("const why = {") :]
    why = why[: why.index("}[command.needs]")]
    said = set(re.findall(r'^\s+(\w+): "', why, re.MULTILINE))
    needed = set(re.findall(r'needs: "(\w+)"', js))
    assert needed <= said, sorted(needed - said)


def test_an_empty_board_opens_at_its_own_zoom_with_a_readable_present():
    """After a board at 16% an empty one opened at 16%; its unfilled Present was blue words on blue."""
    js = _js("whiteboard-groups.js")
    restore = js[js.index("function wbRestoreOrFrameBoard(") :]
    restore = restore[: restore.index("\n  }\n")]
    assert restore.rstrip().endswith("wbFrameBoardOnOpen();")
    assert "if (bounds) wbFrameBoardOnOpen" not in restore
    css = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    filled = css[css.index(".wb-topbar :is(button#wb-present-btn, button#wb-present-more):not(.ghost) {") :][:160]
    assert "background: var(--button-ground)" in filled
    assert "color: var(--on-accent)" in filled


def test_a_phones_format_panel_leaves_the_styled_thing_in_view():
    """Half the board, and the selection slides clear of it: the panel covered the whole board, so a colour was picked blind."""
    css = (ROOT / "frontend/css/library-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"@media \(max-width: 599\.98px\) \{\s*\.wb-format \{[^}]*top: 50%;", css)
    groups = (ROOT / "frontend/js/whiteboard-groups.js").read_text(encoding="utf-8")
    assert "#wb-format" in groups.split("const WB_REVEAL_DOCKS = ")[1].split("\n")[0]
    opened = (ROOT / "frontend/js/whiteboard-format.js").read_text(encoding="utf-8").split("function wbFormatOpen(")[1].split("\n  }\n")[0]
    assert "wbQueueReveal()" in opened


SURFACE = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")


def test_the_docks_lists_leave_the_phones_board_menu_its_own_ids():
    """`wbInitMoreMenu` builds the header's kebab only when nothing wears its id: the dock's
    More tools wore it, and a phone lost every board command behind that button."""
    assert '$("wb-more-toggle")' in _js("whiteboard-commands.js") or 'getElementById("wb-more-toggle")' in _js(
        "whiteboard-commands.js"
    )
    assert 'id="wb-more-' not in SURFACE
    assert 'id="wb-extra-toggle"' in SURFACE and 'id="wb-extra-menu"' in SURFACE


def test_every_shape_in_the_list_is_named():
    """Fifteen outlines with no words: a rounded square and a square, a cloud and a bubble, told apart by guessing."""
    body = SURFACE[SURFACE.index('id="wb-shape-menu"') : SURFACE.index("<!-- Connect: one button")]
    assert body.count("data-tool=") == body.count('class="wb-tool-word"') == 15


def test_a_connector_follows_the_board_as_a_shape_does():
    """Black on a dark board: 1.26:1, against 16:1 for the black shapes it joined."""
    assert len(re.findall(r"wbDefaultInk\(parsed\.color\) \|\| stroke", _js("whiteboard-render-more.js"))) == 2


def test_a_presentation_is_not_refitted_under_itself_and_hands_the_fit_back():
    body = _js("whiteboard-groups.js").split("function wbRefitIfFitted()")[1].split("\n  }")[0]
    assert ".wb-presenting" in body
    assert "if ((wbFit.on = fitted)) wbRefitIfFitted();" in _js("whiteboard-present.js")


def test_the_edit_menus_style_rows_are_one_door():
    """697px of rows in the 659px a 768px window leaves. Label and Comment are the two of the five used often, so
    they are rows; what moves a look from one item to another opens beside the menu."""
    edit = SURFACE[SURFACE.index('id="wb-edit-menu"') : SURFACE.index('id="wb-arrange-menu"')]
    door = edit[edit.index('data-wb-submenu="ph:paint-bucket Style"') :]
    assert 'data-wb-cmd="comment"' in edit and 'data-wb-cmd="comment"' not in door
    assert 'data-wb-cmd="copy-style"' in door and 'data-wb-cmd="reset-style"' in door


def test_a_picked_tool_is_announced_with_or_without_an_aria_label():
    """The dock's rows are named by their visible words, so they carry no aria-label; the
    announcement read only that, and Lasso select was picked in silence."""
    assert 'tool?.getAttribute("aria-label") || tool?.title' in _js("whiteboard-hints.js")
    for tool in ("link-straight", "link-curved", "lasso", "bucket"):
        tag = re.search(rf'<button [^>]*data-tool="{tool}"[^>]*>', SURFACE).group(0)
        assert "title=" in tag and "aria-label=" not in tag


def test_the_format_panels_hook_calls_nothing_a_later_file_hangs_on_the_shared_state():
    """`onSurface` runs its callback at once when the board is already on the page, which it is on a fresh
    install: a call to a later file's function threw there, and the shared state the whole board starts on
    was never handed out. Seen live on an empty data folder by test_wb_offline_outbox."""
    src = _js("whiteboard-format.js")
    hook = src[src.index('\n  onSurface("board", () => {') :]
    hook = hook[: hook.index("\n  });")]
    now = [line for line in hook.splitlines() if re.match(r"    \S", line) and "=>" not in line.split("wbFmtState.")[0]]
    assert not [line for line in now if re.search(r"wbFmtState\.\w+\(", line)]
    assert 'onSurface("board", () => document.querySelectorAll("#wb-format span[data-alpha-for]")' in _js(
        "whiteboard-format-panels.js"
    )


def test_a_board_being_opened_says_its_name_and_that_it_is_opening():
    """1,501 items at 4x CPU: "Default board" over an empty canvas for four seconds."""
    boards = _js("whiteboard-boards.js")
    opening = boards[boards.index("fetchWhiteboardState.opening = async (boardId, board, run)") :]
    opening = opening[: opening.index("\n  };\n")]
    assert "board || mapBoardById(boardId)" in opening
    assert 'loadingLine(known?.type === "map" ? "Opening the map…" : "Opening the board…")' in opening
    wb = _js("whiteboard.js")
    start = wb.index("async function openWhiteboardBoard(boardId, opts = null) {")
    body = wb[start : wb.index("\n}\n", start)]
    assert body.index("const opening = fetchWhiteboardState.opening(") < body.index("await fetchWhiteboardState({")
    assert opening.index("await run();") < opening.index("} finally {") < opening.index("line.remove();"), "a failed open must end its line too"
    assert "openWhiteboardBoard(board.id, { board })" in _js("boards-gallery.js")


def test_a_scheduled_draw_waits_for_the_opening_and_runs_if_it_never_draws():
    """The queued frame drew all 1,501 items in one task just before the stepped open drew them again."""
    items = _js("whiteboard-items.js")
    frame = items[items.index("function wbScheduleRender() {") :]
    frame = frame[: frame.index("\n  }\n")]
    assert frame.index("phases.coming) return;") < frame.index("requestAnimationFrame(")
    #: A frame queued before the open began is called off by it.
    wb = _js("whiteboard.js")
    opening = wb[wb.index("const opening = fetchWhiteboardState.opening(") :]
    assert opening.index("cancelAnimationFrame(wbRenderFrame)") < opening.index("await fetchWhiteboardState({")
    end = _js("whiteboard-boards.js")
    end = end[end.index("if (phases.coming === line) {") :][:120]
    assert "phases.coming = null;" in end and "wbScheduleRender();" in end


def test_escape_closes_the_board_sidebar_and_hands_the_focus_back():
    """Escape twice in the Library search left the sidebar open with the focus in it."""
    state = _js("whiteboard-library-state.js")
    assert 'getElementById("wb-sidebar")?.addEventListener("keydown", wbCloseSidebar.onKey)' in state
    keys = state[state.index("wbCloseSidebar.onKey = (e) => {") :][:420]
    assert "e.defaultPrevented" in keys and "wbCloseSidebar.back();" in keys
    assert 'getElementById("wb-sidebar-close")?.addEventListener("click", () => wbCloseSidebar.back())' in state
    back = state[state.index("wbCloseSidebar.back = () => {") :][:420]
    assert "tab?.checkVisibility() ? tab" in back and "wbInstances.container()" in back


def test_a_library_group_head_is_a_touch_target():
    rule = re.search(r"#wb-sidebar \.wb-lib-group-head \{([^}]*)\}", CSS).group(1)
    assert "min-block-size: var(--target-min)" in rule
