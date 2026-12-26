"""Source text: L-ui-modernisation-6970, a calm composer and one list of chats. The live numbers are in the CHANGELOG line."""

from __future__ import annotations

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[start : css.index("}", start)]


def test_new_chat_is_a_row_in_the_accents_wash():
    """Bare it read as a link floating over the search field, in grey as a slab (the owner, 2026-12-22): one row, one quiet wash."""
    css = _read("css/04-chat-dock-appearance.css")
    row = _rule(css, "#chat-sidebar .chat-new-row {")
    assert "background: var(--accent-soft);" in row and "color: var(--accent-text);" in row
    assert "width: 100%;" in row


def test_an_unsaved_chat_is_titled_by_the_pages_name_not_by_the_button_beside_it():
    assert '$("chat-title").textContent = "Chat";' in _read("js/chat-attach.js")
    assert 'title="Click to rename this conversation">Chat</button></h2>' in _read("surfaces/chat.html")
