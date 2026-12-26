"""Source text: the fixes are JS handlers and CSS rules that the browser sweep (menus.js) measures; pytest has no browser, so these hold their source shapes.

L-general-71: what scratchpad/ui-sweeps/menus.js left on the 5k showcase after the keyboard pass.

The sweep needs a browser; these are the source-level ratchets on each cause (numbers are the sweep's, 1440 unless
said): a switch row in a dock menu stood 34.5px against the buttons' 32 and drew its icon 34px right of theirs; a
board submenu row's icon box was 15.6px against 19.5; Escape with a select's list open closed the menu and left the
list at <body>; Answer length was empty until the Chat pane had been built; the zoom list was 200px for 80px of
content; the sheet's long rows ended in an ellipsis at 390."""

from __future__ import annotations

import re
from pathlib import Path
from tests._css_paths import css08_text
from tests._app_js import frontend_text
from tests._css_unwrap import split_top

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"
JS = ROOT / "frontend" / "js"


def _rule(text: str, selector: str) -> str:
    return re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text).group(1)


def test_a_switch_row_in_a_dock_menu_is_a_menu_row() -> None:
    css = css08_text()
    row = _rule(css, ".doc-dock-menu-list .dock-menu-check,\n.doc-dock-menu-list .doc-dock-menu-check")
    #: The button floor itself, so touch and phone widths get the 44px target too (390 stood at 34.5 against 44).
    assert "min-height: max(var(--target-min), var(--button-min-h))" in row
    assert "padding-block: 0" in _rule(css, "#settings-modal .settings-section .doc-dock-menu-list .dock-menu-check")
    assert "width: 1.25em" in _rule(css, ".doc-dock-menu-list .dock-menu-check > .ph-lead")
    assert "order: 1" in _rule(css, ".doc-dock-menu-list .dock-menu-check > input")
    # the menu-item recipe (padding, flex, floor) names the switch row beside the button row
    assert css.count("  .dock-menu-check,\n") >= 2


def test_a_board_submenu_row_has_the_command_rows_icon_box() -> None:
    #: A group row's icon sits inside its words box (by class: by place, `span:first-child`, the rule restyled every map
    #: topic's plus, 2026-12-24). It must draw the box a command row's icon draws: same width, a box of its own.
    boxes: dict[str, dict[str, str]] = {"command": {}, "submenu": {}}
    for selectors, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css08_text(), flags=re.S)):
        for selector in split_top(selectors.strip()):
            if ".wb-board-menu" not in selector or not selector.endswith("> .ph:first-child"):
                continue
            kind = "submenu" if ".menu-item > .menu-item-words >" in selector else "command"
            boxes[kind].update(re.findall(r"([\w-]+):\s*([^;]+);", body))
    assert boxes["command"].get("width"), "the command rows' icon box is gone"
    assert boxes["submenu"].get("width") == boxes["command"]["width"]
    assert boxes["submenu"].get("display") == "inline-block", "a width means nothing on an inline icon"


def test_escape_leaves_a_selects_open_list_to_close_first() -> None:
    nav = frontend_text("navigation.js")
    body = nav[nav.index("const DETAILS_MENU_OPEN"):]
    body = body[: body.index("true\n);")]
    assert 'document.querySelectorAll(".action-menu:not(.hidden)")' in body
    assert body.index("closeActionMenus()") < body.index("open.open = false")


def test_answer_length_is_filled_when_notes_is_built() -> None:
    panel = (JS / "chat-model-panel.js").read_text(encoding="utf-8")  # the presets moved here from chat.js
    assert 'onSurface("notes", paint);' in panel and 'onSurface("chat", paint);' in panel


def test_the_zoom_list_is_as_wide_as_its_numbers() -> None:
    js = (JS / "value-field.js").read_text(encoding="utf-8")
    assert '.classList.add("value-field-list")' in js
    assert 'group: p.run ? "act" : "value"' in js
    assert "min-width: 0" in _rule((CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8"), ".action-menu.value-field-list")


def test_a_sheet_row_wraps_instead_of_ending_in_an_ellipsis() -> None:
    #: The sheet rules sit with the editor's popup menus now (09-editor.css), not the responsive sheet.
    css = (CSS / "09-editor.css").read_text(encoding="utf-8")
    rule = _rule(css, ".action-menu-card .action-menu .menu-item .ph-text")
    assert "white-space: normal" in rule and "text-overflow: clip" in rule


def test_the_sweep_does_not_call_a_dialog_opener_or_a_lifted_list_a_finding() -> None:
    sweep = (ROOT / "scratchpad" / "ui-sweeps" / "menus.js").read_text(encoding="utf-8")
    assert "select-opener:not([aria-haspopup=\"dialog\"])" in sweep
    assert "wbLiftMenuOffOptionsBar" in sweep
    assert "Math.max(m.natural, m.op.r - m.op.l)" in sweep


def test_the_board_view_menus_switch_rows_are_walked_by_the_arrows():
    """The View menu is mostly switch rows: the arrows found one command and stopped."""
    board = (JS / "whiteboard-clipboard.js").read_text(encoding="utf-8")
    menus = (JS / "menus.js").read_text(encoding="utf-8")
    assert '.wb-menu-row > input[type="checkbox"]' in board and '"menuitemcheckbox"' in board
    assert "':scope [role=\"group\"] > .wb-menu-row > [role=\"menuitemcheckbox\"]'" in menus
