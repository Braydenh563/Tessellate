"""Source text: L-ui-modernisation-6970, a calm composer and one list of chats. The live numbers are in the CHANGELOG line."""

from __future__ import annotations

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[start : css.index("}", start)]


def test_new_chat_is_a_row_with_no_ground_and_no_accent():
    css = _read("css/04-chat-dock-appearance.css")
    row = _rule(css, "#chat-sidebar .chat-new-row {")
    assert "background: transparent;" in row and "border-color: transparent;" in row
    assert "color: var(--muted);" in _rule(css, "#chat-sidebar .chat-new-row > .ph {")


def test_an_unsaved_chat_is_titled_by_the_pages_name_not_by_the_button_beside_it():
    assert '$("chat-title").textContent = "Chat";' in _read("js/chat-attach.js")
    assert 'title="Click to rename this conversation">Chat</button></h2>' in _read("surfaces/chat.html")
