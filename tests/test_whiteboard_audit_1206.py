"""Source text: the board audit rows of 2026-12-06 (L-whiteboard-86 and on) are wiring facts (an observer on the root, a key handler's guard) that only the script's words show without a browser; the live numbers are in the LEDGER evidence.

Each test names its row.
"""

from tests._app_js import frontend_text


def test_theme_switch_repaints_the_board_86() -> None:
    """The stored black and white default inks remap only while rendering, so a theme switch must render again."""
    src = frontend_text("whiteboard-clipboard.js")
    assert "new MutationObserver" in src and '"data-theme"' in src and "wbScheduleRender()" in src
