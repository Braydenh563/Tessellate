"""A new chat's first save gives it an address, so a reload reopens it (L-chat-549).

Source text: "Reloading Ask loses the answer on screen; reloading Chat opens a new
chat. Fix: Reload returns to the open conversation or answer."
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_both_first_saves_record_the_conversation_address():
    js = frontend_text("js/chat-turn-after.js")
    assert 'recordTabVisit("chat", `conv:${created.id}`, created.title || "", { refine: true });' in js
    # The checkpoint and the finished turn both create the conversation.
    assert js.count("chatAddressFor(created)") == 2  # the helper and the checkpoint
    assert js.count("chatAddressFor(saved)") == 1  # the finished turn, sent now or after it was held


def test_the_router_reads_the_conversation_back():
    assert 'chat: { tab: "chat", prefix: "conv:", path: "chat" },' in frontend_text("js/router.js")
