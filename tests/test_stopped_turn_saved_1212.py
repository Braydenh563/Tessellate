"""A turn stopped before its first word keeps its question after a reload (L-chat-535).

Source text: "A turn stopped before the first token is gone after reload. Fix: The
question is saved when it is sent, not when the answer ends."
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_a_stopped_empty_turn_is_persisted():
    js = frontend_text("js/chat-turn.js")
    empty = js.index("chatSendTurn.stage.empty(t);")
    assert "if (t.stopped && !opts.replaceLast) await chatSendTurn.stage.persist(t);" in js[empty : empty + 300]


def test_the_server_keeps_an_empty_stopped_turn(client):
    cid = client.post("/conversations", json={"question": "what did I plan", "answer": "", "stopped": True}).json()["id"]
    messages = client.get(f"/conversations/{cid}").json()["messages"]
    assert messages[0]["content"] == "what did I plan"
    assert messages[1].get("stopped") is True


def test_a_reload_says_it_was_stopped():
    js = frontend_text("js/chat-list.js")
    # Also a turn saved with its thinking alone, which the first rule left as a bare fold.
    assert "replaySavedAssistantMessage.ended(message, handles.bubble);" in js
    assert "if (!message.stopped && !message.thinking && !message.steps?.length) return;" in js
    assert '"Stopped before an answer."' in js
