"""L-chat-1110: the owner asked the guide for which type, which period and which word. `/list` asks all three, and every
line the panel can write for them is one `/list` reads."""

from __future__ import annotations

from datetime import datetime

from tessellate.ai import slash
from tessellate.entry import manager
from tests._app_js import frontend_text

SRC = frontend_text("chat-steps.js")


def test_list_asks_which_word_last_and_it_can_be_skipped():
    assert '{ ask: "Holding which word?", lead: "with", free: true, optional: true }' in SRC
    assert '"meetings"] },' in SRC


def test_the_line_with_a_word_is_read_by_list(session):
    manager.create_entry(session, "# Golf\n\nNine holes with Sam.", "Sport", ["golf"])
    session.commit()
    now = datetime(2026, 10, 17, 12, 0)
    answer = slash.answer(session, '/list notes and meetings edited last week with "nine holes"', now, typed_only=True)
    assert answer and "nine holes" in answer and "Say which" not in answer


def test_the_slash_menu_stays_shut_over_the_panel():
    """Source text: the menu covered the panel's buttons (measured at 1440 and 390), and only a browser can see that."""
    assert "window.chatStepsOwns?.(textarea.value)" in frontend_text("editor.js")
    assert "window.chatStepsOwns = " in SRC
