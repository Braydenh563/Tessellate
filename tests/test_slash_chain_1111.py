"""L-chat-1111: an inferred command says which it picked and offers the others; a question of several lists runs each.

The owner, 2026-10-12: a phrase that could mean several commands offers them as chips and says which it picked, and a
question needing several tools runs them in order, each result in its own part, tied together in the prose. With no
model only (decision 75: the model answers its own way); `ai/slash_chain.py`, wired in `api/chat_service_slash.py`.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import slash, slash_chain
from tessellate.entry import manager

NOW = datetime(2026, 10, 17, 12, 0)


@pytest.fixture()
def notebook(session):
    manager.create_entry(session, "# Golf\n\n- [ ] book a tee time\n\nNine holes with Sam.", "Sport", ["golf"])
    manager.create_entry(session, "# Dentist\n\nCheck-up on Tuesday. Is the night guard covered?")
    session.commit()
    return session


@pytest.mark.parametrize(
    ("said", "reads"),
    [
        ("show my open todos and my pinned notes", [("todo", ""), ("pinned", "")]),
        ("what did I write today and what's due", [("today", ""), ("due", "")]),
        ("how many notes do I have and what's due this week", [("count", ""), ("due", "week")]),
        ("what are my tags, then what categories do I have", [("tags", ""), ("categories", "")]),
        ("which notes have no links and which have no tags", [("orphans", ""), ("untagged", "")]),
        ("which notes have questions in them; what's my oldest note", [("questions", ""), ("oldest", "1")]),
    ],
)
def test_a_question_of_several_lists_is_each_command_in_order(notebook, said, reads):
    assert slash_chain.chain(said) == reads
    text, offered = slash_chain.answer(notebook, said, NOW)
    lead, *parts = text.split("\n\n**")
    assert lead == f"Two answers, in the order asked: {', then '.join(f'/{n} {a}'.rstrip() for n, a in reads)}."
    assert offered == [] and len(parts) == len(reads)
    for part, (name, arg) in zip(parts, reads, strict=True):
        assert f"(/{name} {arg}".rstrip() + ")" in part.split("\n", 1)[0]
        assert part.split("\n\n", 1)[1].startswith(slash.COMMANDS[name].run(notebook, arg, NOW)[:40])


@pytest.mark.parametrize(
    "said",
    [
        "which notes have no tags and no links",  # one list with two filters
        "what did I write today",  # one part: the composer's own
        "what did I write today and how was golf",  # a part that is no command
        "remind me to call mum and show my pinned notes",  # a making command is never chained
        "what did the dentist say and what is due",  # the first part is a question about a note
        "show my pinned notes and my pinned notes",  # the same command twice
    ],
)
def test_a_question_that_is_not_several_commands_is_left_alone(said):
    assert slash_chain.chain(said) is None


def test_a_phrase_with_two_readings_says_the_one_picked_and_offers_the_other(notebook):
    text, offered = slash_chain.answer(notebook, "which pinned notes have no tags", NOW)
    assert text.startswith("Read as /untagged. It could also mean /pinned.\n\n")
    assert offered == ["/pinned"]


@pytest.mark.parametrize("said", ["which notes are starred", "which notes have no links", "what open questions do I have"])
def test_a_phrase_with_one_reading_is_answered_as_before(notebook, said):
    assert slash_chain.answer(notebook, said, NOW) is None
    assert slash.answer(notebook, said, NOW) == slash.answer(notebook, f"/{slash.infer(said)[0]}", NOW)


def _events(client, question: str) -> tuple[str, list[str]]:
    text, asks = [], []
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                if event.get("type") == "answer":
                    text.append(event["delta"])
                if event.get("type") == "offer" and event["offer"].get("kind") == "ask":
                    asks += event["offer"]["asks"]
    return "".join(text), asks


def test_the_chat_turn_carries_the_chain_and_the_offer(client, notebook):
    text, _ = _events(client, "show my open todos and my pinned notes")
    assert text.startswith("Two answers, in the order asked: /todo, then /pinned.")
    assert "**Open checkboxes** (/todo)" in text and "book a tee time" in text and "**Pinned notes** (/pinned)" in text
    text, asks = _events(client, "which pinned notes have no tags")
    assert text.startswith("Read as /untagged.") and "/pinned" in asks


def test_a_typed_command_is_never_chained(client, notebook):
    text, _ = _events(client, "/todo")
    assert not text.startswith("Two answers")
