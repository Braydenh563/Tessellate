"""What is still to do about a name, asked in Ask: the same open items its page lists, never a second reading of them.
Dates are set by hand."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import room_ask
from tessellate.core.database import Reminder
from tests.test_char_entity_page import _entity, _note

DAY = datetime(2026, 9, 3, 10)
NOW = datetime(2026, 9, 10, 12)


@pytest.fixture
def library(client, session):
    plan = _note(session, "Seed library plan\n- [ ] Order the paper envelopes\n- [x] Measure the shelf\n- [ ] Ask Priya about the shelf", DAY)
    hinge = _note(session, "The seed library still needs a drawer in the hall. The hinge arrived.", DAY + timedelta(days=1))
    secret = _note(session, "Seed library money\n- [ ] Hide the bank letter", DAY, private=True)
    session.add_all([
        Reminder(entry_id=plan.id, text="Collect the cabinet", due_at=DAY + timedelta(days=20)),
        Reminder(text="Seed library: pay the sign maker", due_at=DAY + timedelta(days=2)),
        Reminder(text="Seed library: old and done", due_at=DAY, done=True),
    ])
    session.commit()
    return plan, hinge, secret


@pytest.mark.parametrize("asked", [
    "What do I still need for the seed library?", "what is still needed for the seed library", "What's left to do on the Seed library?",
    "what else do I need for the seed library", "what is still open for Seed library",
])
def test_the_answer_is_what_the_page_lists(client, session, library, asked):
    entity = _entity(session, "Seed library", library[0], kind="project")
    items = client.get(f"/entities/{entity}").json()["open_items"]
    assert [i["text"] for i in items] == ["Seed library: pay the sign maker", "Collect the cabinet", "Order the paper envelopes", "Ask Priya about the shelf"]
    reply = room_ask.answer(session, asked, NOW)
    lines = [line for line in reply.text.splitlines() if line.startswith("- ")]
    assert len(lines) == len(items) and all(line.startswith(f"- {item['text']}") for line, item in zip(lines, items, strict=True))
    assert reply.text.startswith("Four things are still open for Seed library:")
    assert "was due" in lines[0]
    assert {"note_id": library[0].id, "sentence": "Order the paper envelopes"} in reply.cites
    assert "bank letter" not in reply.text and "hinge" not in reply.text


def test_a_name_with_no_page_yet_is_answered_the_same_and_makes_none(client, session, library):
    reply = room_ask.answer(session, "What do I still need for the seed library?", NOW)
    assert reply.text.count("\n- ") == 4
    assert client.get("/entities").json() == []


@pytest.mark.parametrize("asked", ["what do I still need for dinner", "what do I still need to read for history", "what's left on the plan", "what do I need", "seed library"])
def test_a_question_with_no_such_name_is_left_to_the_notes(session, library, asked):
    assert room_ask.answer(session, asked, NOW) is None


def test_ask_streams_the_same_list(client, session, library):
    _entity(session, "Seed library", library[0], kind="project")
    said = client.post("/chat/stream", json={"question": "What do I still need for the seed library?", "notes_only": True}).text
    assert "Order the paper envelopes" in said and "pay the sign maker" in said and "hinge" not in said.split('"type": "grounding"')[0]


def test_a_checklist_the_answer_lists_whole_is_not_carded_again(session, library):
    from tessellate.ai import composer_items

    whole = "- Order the paper envelopes\n- Ask Priya about the shelf"
    assert composer_items.cited(session, [library[0].id], "what do I still need", whole) is None
    assert composer_items.cited(session, [library[0].id], "what do I still need", "Order the paper envelopes") is not None
