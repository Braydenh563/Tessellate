"""Source text: the board audit rows of 2026-12-06 (L-whiteboard-86 and on) are wiring facts (an event settings.js fires on a theme change, a key handler's guard) that only the script's words show without a browser; the live numbers are in the LEDGER evidence.

Each test names its row.
"""

from tests._app_js import frontend_text


def test_theme_switch_repaints_the_board_86() -> None:
    """The stored black and white default inks remap only while rendering, so a theme switch must render again."""
    src = frontend_text("whiteboard-clipboard.js")
    assert 'addEventListener("appearance-changed"' in src and "wbScheduleRender()" in src
    assert 'dispatchEvent(new Event("appearance-changed"))' in frontend_text("settings.js")


def test_space_is_not_swallowed_on_a_focused_control_87() -> None:
    """The Space-to-pan handler returns before preventDefault when focus is on a button, tab or switch."""
    src = frontend_text("whiteboard-menus.js")
    start = src.index('if (e.code === "Space") {')
    block = src[start : src.index("wbSetSpaceHeld(true)", start)]
    assert "[role='switch']" in block and "button" in block
    assert block.index("[role='switch']") < block.index("e.preventDefault()")


def test_set_default_style_drops_null_keys_88() -> None:
    """A sticky's null fields went to the server and got a 422; setDefault filters them before the PUT."""
    src = frontend_text("whiteboard-format-panels.js")
    body = src[src.index("async function setDefault()") : src.index("async function clearDefault()")]
    assert "v != null" in body and body.index("v != null") < body.index("wbSetBackground")


def test_back_is_not_held_by_the_opening_guard_89() -> None:
    """The five-second guard on the gallery's show() must stand aside while the history walks."""
    src = frontend_text("boards-gallery.js")
    start = src.index("showBoardsGallery()")
    block = src[start : start + 900]
    assert "tabHistory.navigating" in block and block.index("tabHistory.navigating") < block.index("performance.now() - opening")


def test_a_new_board_records_its_visit_90() -> None:
    """wbCreateBlankBoard records `board:{id}` with the title, so the address and the window title name it."""
    src = frontend_text("whiteboard-boards.js")
    assert 'recordTabVisit("library", `board:${board.id}`' in src


def test_a_drag_keeps_connector_end_sizes_for_the_gesture_91() -> None:
    """objDragStart opens the size cache and wbItemBBox stores what it measures, so a move reads no layout."""
    drag = frontend_text("whiteboard-items-drag.js")
    boxes = frontend_text("whiteboard-groups.js")
    assert "wbMapNodeSizeCache = new Map()" in drag[drag.index("function objDragStart") : drag.index("function objDragMove")]
    assert "wbMapNodeSizeCache?.set(item.id, { w, h })" in boxes


def test_escape_on_a_keyboard_menu_keeps_selection_and_focus_93() -> None:
    """A capture-phase Escape closes the open menu, stops the board's cascade and refocuses the canvas."""
    src = frontend_text("whiteboard-ctxmenu.js")
    start = src.index("Escape closes a menu opened from the keyboard")
    block = src[start : start + 900]
    assert "stopImmediatePropagation" in block and '$("whiteboard-container")?.focus' in block and block.rstrip().count("}, true);") >= 1


def test_a_map_with_nothing_selected_takes_its_root_on_a_key_94() -> None:
    src = frontend_text("whiteboard-menus.js")
    block = src[src.index("A map with nothing selected takes its root") :][:900]
    assert 'selectWbItem("object", root.id)' in block and '"Home"' in block


def test_tools_and_items_carry_state_and_names_92() -> None:
    """The rail's tools say aria-pressed and each painted object has a role and the announcer's name."""
    assert 'b.setAttribute("aria-pressed", String(b.classList.toggle("active", b.dataset.tool === tool)))' in frontend_text("whiteboard-render.js")
    items = frontend_text("whiteboard-items.js")
    assert 'this.setAttribute("aria-label", wbItemSpokenName("object", d))' in items


def test_present_picker_name_starts_with_the_page_101() -> None:
    src = frontend_text("whiteboard-present.js")
    assert "`Page ${at + 1} of ${steps.length}, ${steps[at].title()}. Go to a page`" in src


def test_sticky_grip_ink_comes_from_its_paper_103() -> None:
    """The sticky's grip glyph is not the theme's muted token (1.87:1 on the yellow paper)."""
    from tests._css_paths import css_glob_text

    css = css_glob_text()
    start = css.index(".wb-object-text.wb-sticky > .wb-object-grip {")
    block = css[start : css.index("}", start)]
    assert "--wb-paper" in block and "muted" not in block


def test_layer_row_buttons_carry_a_name_106() -> None:
    """The Pages row's present button (and every layer button) has an aria-label as well as a title; the scroll arrows already carry one."""
    src = frontend_text("whiteboard-library-layers.js")
    body = src[src.index("function wbLayerButton") : src.index("// --- Named layers")]
    assert "aria-label" in body
    assert 'setAttribute("aria-label", side === 1' in frontend_text("scroll-row.js")


def test_gallery_defaults_to_rows_on_a_phone_102() -> None:
    """With no saved view, the board gallery draws rows at phone width; a saved choice still wins."""
    # The rule moved to `libraryView()` (library-doc-types.js) so the Documents list shares it; the gallery calls it.
    assert 'libraryView("boards") === "list"' in frontend_text("boards-gallery.js")
    src = frontend_text("library-doc-types.js")
    #: The new design opens as cards at every width; the ordinary look carries no `data-design`.
    assert 'saved || (!document.documentElement.dataset.design && window.matchMedia("(max-width: 600px)").matches && "list")' in src
    assert 'return rows === "list" ? "list" : "grid";' in src
