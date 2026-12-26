"""Source text: the bar is wired by a key handler and a lazy entry whose effect needs a browser; the sweep drove it, this pins the wiring. L-chat-858: Ctrl+/ away from any writing opens the agent popup with the command list; its menu keeps the chat."""
from tests._app_js import app_js_text


def test_ctrl_slash_falls_back_to_the_command_bar():
    js = app_js_text()
    assert "if (!editorOpenMenuByShortcut()) openCommandBar();" in js
    assert "function openCommandBar()" in js
    assert 'new InputEvent("input"' in js


def test_the_palette_menu_can_open_the_conversation_in_chat():
    js = app_js_text()
    assert "Open in chat" in js
    assert "cmdPaletteSaveAsChat({ open: true })" in js


def test_the_bar_is_in_the_lazy_entries_and_the_help():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    assert '"openCommandBar"' in (root / "frontend/js/lazy-entries.js").read_text()
    assert "Open in chat" in (root / "src/tessellate/ai/help_topics_core_tail.py").read_text()
