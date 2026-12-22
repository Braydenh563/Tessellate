"""Source text: the owner's live reports of 2026-12-22 on Chat's bar, each a fault that only a browser shows
(driven by hand then; scratchpad/ui-sweeps/chatlive1222.js is the measured half).

The pill drew every persona on its second press (the open menu had left the wrap, so its rows went into the pill), the
emoji panel ended 48px under the window (placed before its tiles came), a toast sat on the composer, and the dimmed
layer's resize cursor was inherited by everything in the dialog.
"""

from pathlib import Path

from tests._app_js import frontend_text

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_the_voice_menus_rows_go_into_its_menu_and_never_the_pill() -> None:
    pill = frontend_text("chat-model-panel.js").split("function chatVoicePill()", 1)[1].split("\n};", 1)[0]
    assert "const menu = wrap.lastChild;" in pill and "kebabMenu.rows(menu, items)" in pill
    assert "kebabMenu.rows(wrap.lastChild" not in pill


def test_the_picker_is_as_tall_when_placed_as_when_its_tiles_have_come() -> None:
    rule = (CSS / "icon-picker.css").read_text(encoding="utf-8").split(".icon-picker.help-popover {", 1)[1].split("}", 1)[0]
    assert "\n  height: min(" in rule and "max-height" not in rule


def test_a_toast_keeps_off_the_whole_composer() -> None:
    place = frontend_text("toast-place.js")
    assert 'querySelector("#tab-chat .chat-dock")' in place and '"#chat-messages .msg-actions"' in place


def test_the_dimmed_layers_cursor_goes_when_the_pointer_enters_the_panel() -> None:
    hover = frontend_text("panel-edges.js").split("panelAdopt.rimHover = (e) => {", 1)[1].split("\n  };", 1)[0]
    assert 'e.target !== scrim) return void (scrim.style.cursor &&= "")' in hover
