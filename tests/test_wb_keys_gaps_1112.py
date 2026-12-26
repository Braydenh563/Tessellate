"""Source text: the page code under test (script or stylesheet) runs only in a browser and there is no DOM here, so this asserts on its source.

The draw.io keys the board lacked (WHITEBOARD_PLAN section 11, 2026-11-12).

Behaviour is measured by `scratchpad/ui-sweeps/wbkeys2.js`; these hold the wiring: each key sits on its
command (so the palette, the help sheet and the key reader read one chord), no two board commands share a
chord, and every chord an app shortcut also owns is one the board is meant to take while it has the keys.
"""

from __future__ import annotations

from tests._app_js import frontend_text
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
COMMANDS = frontend_text("whiteboard-commands.js")
KEYS = (JS / "whiteboard-keys.js").read_text(encoding="utf-8")
BOARD = frontend_text("whiteboard.js")
WIRING = (JS / "settings-wiring.js").read_text(encoding="utf-8")

NEW_KEYS = {
    "edit-data": "Ctrl+M",
    "select-shapes": "Ctrl+Shift+I",
    "turn-90": "Ctrl+R",
    "copy-image": "Ctrl+Alt+X",
    "copy-svg": "Ctrl+Alt+Shift+X",
    "copy-size": "Alt+Shift+F",
    "paste-size": "Alt+Shift+V",
    "copy-data": "Alt+Shift+B",
    "paste-data": "Alt+Shift+E",
    "clear-waypoints": "Alt+Shift+R",
    "enter-group": "Ctrl+Shift+End",
    "font-bigger": "Ctrl+Shift+Plus",
    "font-smaller": "Ctrl+Shift+Minus",
    #: L-whiteboard-22: draw.io's Alt+Shift+L, T and N (edit link, tooltip, note: the board's note on an item is its comment
    #: thread), and the tags key: Ctrl+K stays the app's command palette, so tags take Alt+Shift+K beside them.
    "item-link": "Alt+Shift+L",
    "edit-tooltip": "Alt+Shift+T",
    "comment": "Alt+Shift+N",
    "edit-tags": "Alt+Shift+K",
    #: 2026-11-14 (WHITEBOARD_PLAN section 11): collapse and expand a frame (draw.io's Ctrl+Home and Ctrl+End), the two View
    #: switches for the connection arrows and points (Alt+Shift+A, O) and edit connection points (Alt+Shift+Q).
    "collapse-frame": "Ctrl+Home",
    "expand-frame": "Ctrl+End",
    "view-grips": "Alt+Shift+A",
    "view-ports": "Alt+Shift+O",
    "edit-ports": "Alt+Shift+Q",
}


def _rows() -> dict[str, dict[str, str]]:
    block = COMMANDS[COMMANDS.index("const WB_COMMANDS = appName.live([") :]
    block = block[: block.index("\n]);\n")]
    rows = {}
    for line in block.splitlines():
        found = re.search(r'\{ id: "([\w-]+)".*?keys: "([^"]*)", surface: "(\w+)"', line)
        if found:
            rows[found.group(1)] = {"keys": found.group(2), "surface": found.group(3)}
    return rows


def test_every_new_key_sits_on_its_command() -> None:
    rows = _rows()
    for command, keys in NEW_KEYS.items():
        assert rows[command]["keys"] == keys, command


def test_the_key_reader_binds_each_of_them() -> None:
    bound = re.search(r"const BOUND = \[(.*?)\];", KEYS, re.S).group(1)
    for command in NEW_KEYS:
        assert f'"{command}"' in bound, command
    assert 'ungroup: "Ctrl+Shift+U"' in KEYS and '"leave-group": "Ctrl+Shift+Home"' in KEYS
    assert 'addEventListener("keydown", onKey, true)' in KEYS


def test_no_two_board_commands_share_a_chord() -> None:
    seen: dict[tuple[str, str], str] = {}
    for command, row in _rows().items():
        if not row["keys"] or row["surface"] == "map":
            continue
        for surface in ("board",) if row["surface"] == "board" else ("board",):
            clash = seen.get((surface, row["keys"]))
            assert clash is None, f"{command} and {clash} both take {row['keys']}"
            seen[(surface, row["keys"])] = command
    assert ("board", "Ctrl+Shift+U") not in seen and ("board", "Ctrl+Shift+Home") not in seen


def test_no_new_board_key_takes_an_app_shortcut() -> None:
    app = set(re.findall(r'\{ keys: "([^"]+)"', WIRING))
    mine = set(NEW_KEYS.values()) | {"Ctrl+Shift+U", "Ctrl+Shift+Home", "F2"}
    shared = app & mine
    #: Changed 2026-11-12 (orchestrator review): the board first took Ctrl+Shift+A, E, R and Y from Atlas,
    #: selection actions, record and the companion; those stay the app's, so no new board key is an app key.
    #: F2 is shared since L-ui-modernisation-14 put "rename the row you are on" in the app's table: the app's
    #: F2 acts only with the focus on a list row (`closest(ROW_MENU_HOSTS)`), the board's only with the keys on a
    #: board, so the two never meet; any other shared key is still a theft.
    assert shared <= {"F2"}, shared
    # The app's F2 runs in shortcut-run.js now (split out of settings-wiring.js).
    assert "document.activeElement.closest(ROW_MENU_HOSTS)" in (JS / "shortcut-run.js").read_text(encoding="utf-8")
    # Taken in the capture phase, ahead of the app's document listener, and only while a board has the keys.
    assert "wbBoardHasFocus()" in KEYS and "e.stopImmediatePropagation()" in KEYS


def test_a_key_with_a_browser_meaning_goes_on_unless_the_command_applies() -> None:
    idle = re.search(r"const PASS_WHEN_IDLE = new Set\(\[(.*?)\]\)", KEYS, re.S).group(1)
    for command in ("turn-90", "font-bigger", "font-smaller", "collapse-frame", "expand-frame"):
        assert f'"{command}"' in idle, command


def test_f2_writes_like_enter_and_slash_goes_to_the_library() -> None:
    assert '(e.key === "Enter" || e.key === "F2")' in BOARD
    assert re.search(r'e\.key === "/"[^}]*?wbOpenSidebar\("library"\)', BOARD, re.S)


def test_ctrl_arrow_resizes_by_one_and_a_burst_is_one_undo_step() -> None:
    assert "e.shiftKey ? (wbSnapOn() ? WB_GRID_SPACING : 10) : 1" in BOARD
    body = BOARD[BOARD.index("wbBoardState.resizeOnce = async function") :]
    body = body[: body.index("// Extract notes")]
    assert "wbBoardState.resizeBurst" in body and "WB_NUDGE_BURST_MS" in body
    assert 'kind: "scale"' in body, "Repeat last takes the resize as the nudge is taken"


def test_the_data_clip_is_one_undo_step_through_the_format_apply() -> None:
    fmt = frontend_text("whiteboard-format.js")
    block = fmt[fmt.index("wbFmtState.dataKeys = (() => {") :]
    block = block[: block.index("})();")]
    assert 'wbFmtApply("props"' in block


def test_the_help_sheet_lists_each_new_key() -> None:
    for command in NEW_KEYS:
        assert f'{{ cmd: "{command}"' in COMMANDS, command
    assert '{ cmd: "text", also: ["F2"] }' in COMMANDS
    assert '{ cmd: "ungroup", also: ["Ctrl+Shift+U"] }' in COMMANDS
    assert '{ cmd: "leave-group", also: ["Ctrl+Shift+Home"] }' in COMMANDS


def test_the_app_slash_steps_aside_on_a_board() -> None:
    body = BOARD[BOARD.index("function wbOwnsChord(") :]
    body = body[: body.index("async function wbFlushNudge")]
    assert 'e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) return true' in body


def test_the_apps_own_chords_stay_the_apps() -> None:
    """Ctrl+Shift+A (Atlas from anywhere), E (selection actions), R (record) and Y (the companion) are the
    app's keys in the settings registry; draw.io's select none, select connectors, clear default style and
    autosize keep no key on a board rather than take them (2026-11-12, orchestrator review)."""
    for command in ("select-none", "select-connectors", "clear-default-style", "auto-size"):
        assert _rows()[command]["keys"] == "", command
    bound = re.search(r"const BOUND = \[(.*?)\];", KEYS, re.S).group(1)
    for command in ("select-none", "select-connectors", "clear-default-style", "auto-size"):
        assert f'"{command}"' not in bound, command


def test_enter_on_a_focused_button_is_the_buttons_own() -> None:
    """Review 5883430964: with a shape selected, Enter on a Format panel button (Add point) opened the shape's label
    instead of pressing the button, so the keyboard path never ran (sweep wbports-offsets.js)."""
    assert "&& !(e.key === \"Enter\" && document.activeElement?.closest(\"button, [role='button'], a[href], summary\"))" in BOARD


def test_ctrl_k_and_the_app_keys_for_super_and_subscript_stay_the_apps() -> None:
    """L-whiteboard-22 (INBOX decision taken 2026-11-13): Ctrl+K is the palette, Ctrl+. stops an answer and Ctrl+,
    opens Settings, so no board command takes them; superscript and subscript are on the Text style menu."""
    for chord in ("Ctrl+K", "Ctrl+.", "Ctrl+,"):
        assert all(row["keys"] != chord for row in _rows().values()), chord


def test_the_tooltip_key_opens_the_data_tab_on_the_tooltip_field() -> None:
    row = COMMANDS[COMMANDS.index('{ id: "edit-tooltip"') :]
    assert "run: () => wbFmtState.dataKeys.tooltip() }" in row[: row.index("\n")]
    fmt = frontend_text("whiteboard-format.js")
    body = fmt[fmt.index("  function tooltip() {") :]
    body = body[: body.index("\n  }\n")]
    assert 'wbFormatOpen("data", { focus: false })' in body and '"wb-fmt-tip"' in body and "field.focus()" in body
