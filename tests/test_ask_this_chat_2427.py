"""L-chat-2427: "rename this chat" said in Ask names the chat open in the Chat tab, and says so.

Ask keeps no chat of its own: it offered to rename one that was not on the page, with no word of where it was."""

from __future__ import annotations

import json

import pytest


def _asked(client, question: str, **more) -> tuple[str, list[dict]]:
    body = {"question": question, "history": [], **more}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    said = "".join(e.get("delta") or "" for e in events if e.get("type") == "answer")
    return said, [e for e in events if e.get("steps")]


@pytest.fixture
def chat(client) -> dict:
    return client.post("/conversations", json={"question": "Plan the Paris trip", "answer": "Fine."}).json()


@pytest.mark.parametrize(("question", "verb"), [("rename this chat to Mossy", "rename"), ("pin this chat", "pin")])
def test_ask_says_the_chat_is_the_one_open_in_the_chat_tab(client, chat, question, verb):
    said, cards = _asked(client, question, notes_only=True, chat_id=chat["id"])
    assert said.startswith(f"Ask keeps no chat to {verb}, so this is the one open in the Chat tab. ")
    assert "Paris" in said and len(cards) == 1


@pytest.mark.parametrize(("question", "verb"), [("rename this chat to Mossy", "rename"), ("pin this chat", "pin")])
def test_ask_with_no_open_chat_offers_nothing_and_says_why(client, chat, question, verb):
    said, cards = _asked(client, question, notes_only=True)
    assert said.startswith(f"Ask keeps no chat to {verb}, and none is open in the Chat tab.")
    assert cards == []


def test_the_chat_tab_and_a_chat_named_by_its_title_read_as_before(client, chat):
    said, cards = _asked(client, "rename this chat to Mossy", chat_id=chat["id"])
    assert "Ask keeps" not in said and len(cards) == 1
    said, cards = _asked(client, "rename the chat about Paris to Mossy", notes_only=True, chat_id=chat["id"])
    assert "Ask keeps" not in said and len(cards) == 1
