"""Source text: The board's Present caption, phone title focus and export hint run in a lazy whiteboard bundle that needs a browser; the sweeps (wbpresent, wbframes) drive them.

L-whiteboard-2132: Present's live region, the phone new board, the export dialog over a tool hint."""
from pathlib import Path

JS = Path("frontend/js")


def test_present_page_is_announced_not_a_live_slot():
    html = Path("frontend/surfaces/library.html").read_text()
    slot = html[html.index('id="wb-present-count"'):][:200]
    assert "aria-live" not in slot
    assert "wbAnnounce(`Page ${at + 1} of ${steps.length}" in (JS / "whiteboard-present.js").read_text()


def test_phone_new_board_does_not_focus_the_title():
    src = (JS / "whiteboard-boards.js").read_text()
    assert "if (window.innerWidth > WB_MAP_PHONE_MAX_WIDTH) renameCurrentBoard();" in src


def test_export_dialog_drops_tool_hints():
    src = (JS / "whiteboard-export.js").read_text()
    i = src.index('overlay.className = "modal-overlay confirm-overlay wb-export-overlay"')
    assert "dropToolHints()" in src[i - 300:i]
