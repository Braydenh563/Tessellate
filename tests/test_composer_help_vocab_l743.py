"""App vocabulary reads as a help ask (L-chat-743, deep audit composer C-15): "what's the difference between Ask and Chat"
is answered from the Guide topic, not by comparing notes that hold those words. Fixed day."""

from __future__ import annotations

from tessellate.ai import help_chat


def test_a_difference_between_app_parts_is_a_how_to_frame():
    assert help_chat.names_app("what's the difference between Ask and Chat")
    assert help_chat.names_app("what is the difference between ask and chat")
