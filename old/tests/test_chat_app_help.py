"""Chat and the agents read the app's own help for a how-to question.

The owner, with a screenshot of Chat answering "how should I use the knowledge
graph??" from the notes: "give the chat tab chat ai and agent access to the
help info as well in case users ask it questions for help"."""

from __future__ import annotations

from tessellate.ai import help_chat, librarian


def test_a_how_to_question_about_the_app_gets_the_help():
    block = help_chat.help_block_for("how should I use the knowledge graph??")
    assert "Tessellate's own help" in block
    assert "Graph" in block


def test_a_question_about_the_notes_gets_none():
    assert help_chat.help_block_for("what did I write about bread") == ""
    assert help_chat.help_block_for("make a note about bread") == ""


def test_the_block_rides_with_the_question_not_the_system_prompt():
    messages = librarian.build_messages("how do I use the graph?", [])
    assert "Tessellate's own help" not in messages[0]["content"]
    assert "Tessellate's own help" in messages[-1]["content"]


def test_the_block_is_bounded():
    block = help_chat.help_block_for("how do I use chat, notes, the graph and search?")
    assert len(block) < help_chat.HELP_BLOCK_MAX_CHARS + 200


def test_with_tools_on_the_help_itself_answers(ai_client, fake_ollama):
    """The help rode along an agent's request until L-general-3110: now the Guide's own prompt answers, with the topic
    in it, no tools and no note."""
    ai_client.post("/chat/stream", json={"question": "how do I use the graph?", "use_tools": True})
    assert not getattr(fake_ollama, "tool_rounds", None)
    sent = " ".join(m["content"] for m in fake_ollama.chat_calls[-1])
    assert "Reference notes for this question" in sent and "Graph" in sent


def test_a_notes_question_sharing_one_word_with_a_topic_gets_no_help():
    """Deep audit 1212 AI row 7 (L-chat-529): "what is the boiler code?" put
    the "Code documents" topic into the prompt on the one word "code"."""
    messages = librarian.build_messages("what is the boiler code?", [])
    assert "Tessellate's own help" not in messages[-1]["content"]
