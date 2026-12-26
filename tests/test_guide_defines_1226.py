"""The Guide says what a thing of the app's is from the topic on it (L-chat-7737): "What is a board?" was answered from
the topic on dropping a PDF, and "What's a tag?" from the notebook's own list."""

from __future__ import annotations

import pytest

ASKED = [
    ("What is a board?", "what-is-board"),
    ("what's a map", "what-is-board"),
    ("What's a tag?", "tags-categories"),
    ("what is a category?", "tags-categories"),
    ("what is a space?", "spaces"),
    ("what is a skill?", "skills"),
    ("what are properties", "properties"),
    ("what is a document", "documents"),
    ("what is the timeline", "timeline"),
]


@pytest.mark.parametrize(("question", "topic"), ASKED)
def test_what_a_thing_of_the_apps_is_comes_from_its_own_topic(ai_client, fake_ollama, question, topic):
    from tessellate.ai import help_chat

    assert help_chat.topics_for(question)[0]["id"] == topic
    said = ai_client.post("/help/ask", json={"question": question, "history": []}).json()
    assert said["source"]["used"] == "app", said
    read = "\n".join(str(m.get("content")) for m in (fake_ollama.tool_rounds + fake_ollama.chat_calls)[-1])
    assert next(t for t in help_chat.HELP_TOPICS if t["id"] == topic)["body"][:60] in read
