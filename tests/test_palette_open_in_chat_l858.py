"""Source text: the palette is browser JS that pytest cannot run.

L-chat-858: the palette's free-text query offers an "Open in chat" row.

Source level (the palette is browser JS). Half (a), Ctrl+/ into command mode, is
closed as taken: Ctrl+/ is the `editorMenu` shortcut (blocks and commands menu).
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _text(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_free_text_offers_an_open_in_chat_row_that_sends_to_chat():
    """Source text: the row runs in a browser with Chat loaded, which no test here drives; the app run is in the CHANGELOG line (L-chat-858)."""
    src = _text("app-palette.js")
    assert "function paletteOpenInChatRow(" in src
    body = src.split("function paletteOpenInChatRow(", 1)[1].split("\n  }\n", 1)[0]
    assert "Open in chat" in body
    assert 'switchTab("chat")' in body and "sendChatMessage(" in body
    # Offered from the matches, and never in the ">" commands mode.
    assert "paletteOpenInChatRow(typed)" in src


def test_ctrl_slash_stays_the_editor_menu():
    """Source text: a shortcut table is data, so reading it is the assertion; no key is pressed in a test here."""
    reg = _text("settings-wiring.js")
    assert 'editorMenu: { keys: "Ctrl+/"' in reg
    assert 'palette: { keys: "Ctrl+K"' in reg
