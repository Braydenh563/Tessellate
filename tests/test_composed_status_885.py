"""L-chat-885: an answer composed with no model said "The model is writing…",
aloud, in the chat's status line.

Source text: the handler needs a live stream; the running app is the measure."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_no_model_is_named_for_a_composed_answer():
    assert 'if (!t.meta?.composed) statusTo("The model is writing…");' in frontend_text("chat-turn-stream.js")
