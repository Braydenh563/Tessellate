"""A turn that asks nothing of the notebook lists nothing from it (owner, 2026-12-24, four turns of one chat): "heyy" carried
"Sources: 1 bookmark, 1 chat", "yeah" an Evidence chip, "what can you show me?" a stray note and the chip "What does What like?"."""

from __future__ import annotations

import json

import pytest

NOTE = "# What People Like\n\nHeyy is a fine hello, and yeah, she likes ice breakers. Show me how you like it."


@pytest.fixture()
def said(client, session):
    from tessellate.entry import manager
    from tessellate.core.database import Bookmark

    manager.create_entry(session, NOTE)
    session.add(Bookmark(url="https://example.com/tides", title="Heyy, what upp, yeah"))
    session.commit()

    def ask(question: str) -> dict:
        lines = [json.loads(row.removeprefix("data: ")) for row in client.post("/chat/stream", json={"question": question}).text.splitlines() if "{" in row]
        return {line["type"]: line for line in lines}

    return ask


def test_the_words_are_there_to_be_found(said, session) -> None:  # noqa: ARG001
    """The control: the search the turns below no longer run finds the bookmark."""
    from tessellate.api import chat_items

    assert [key[0] for key, _ in chat_items.matched(session, ["heyy"], "heyy")] == ["bookmark"]


@pytest.mark.parametrize("turn", ["heyy", "what upp", "yeah", "ok cool"])
def test_small_talk_lists_no_source_and_no_evidence(said, turn: str) -> None:
    seen = said(turn)
    assert seen["meta"]["raw_results"] == [] and "why" not in seen and seen["answer"]["delta"]


@pytest.mark.parametrize("turn", ["what can you show me?", "what can you tell me", "what else can you show me"])
def test_what_it_can_show_is_the_tour(said, turn: str) -> None:
    from tessellate.ai import intent

    assert intent.classify(turn) == intent.ABOUT_APP and intent.classify("what can you show me about bread") == intent.NOTES
    assert said(turn)["meta"]["raw_results"] == []


def test_a_question_word_is_nobody() -> None:
    from tessellate.ai import composer_turn_frame

    assert composer_turn_frame._person("what can you show me?", {"content": NOTE}) == ""
    assert composer_turn_frame._person("what does priya like?", {"content": "# Lunch\n\nWith Priya. She likes soup."}) == "Priya"
