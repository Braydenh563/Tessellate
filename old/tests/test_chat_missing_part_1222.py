"""Review findings with no model (2026-12-22): a bare "add a task" asks what the task is and the next
message is the task; "what can you change?" typed is the capability answer the chip gives; and four
copy faults (a verb phrase as a subject, a split date range, an expired card's invitation)."""

from __future__ import annotations

import pytest

from tessellate.ai import capability, composer_suggest, realise
from tests import _ask_set
from tests._clock import pin_clock
from tests.test_chat_scripts_1907 import Chat


@pytest.fixture
def talk(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES[:6]:
        manager.create_entry(session, note)
    session.commit()
    return lambda: Chat(client)


ASKS = [
    ("add a task", "task", "buy stamps"),
    ("new task", "task", "write the report"),
    ("create a task", "task", "to call Sam on friday at 9"),
    ("add a to-do", "task", "move the car"),
    ("add a goal", "goal", "run a marathon"),
    ("new goal", "goal", "read ten books"),
    ("make a note", "new", "buy milk"),
    ("add a reminder", "reminder", "to call Sam on friday at 9"),
    ("remind me", "reminder", "to call Sam on friday at 9"),
    ("set a reminder", "reminder", "call Sam on friday at 9"),
]


@pytest.mark.parametrize("ask,kind,reply", ASKS, ids=[a for a, _, _ in ASKS])
def test_a_bare_ask_asks_for_the_part_and_takes_the_next_message_as_it(talk, ask, kind, reply):
    chat = talk()
    asked = chat.say(ask)
    assert not asked["steps"], asked
    assert asked["text"].startswith("What "), asked["text"]
    done = chat.say(reply)
    assert done["steps"], done["text"]
    step = done["steps"][0]
    words = reply.removeprefix("to ").split(" on friday")[0]
    assert words.lower() in str(step["arguments"]).lower(), step
    assert "note:" not in str(step["arguments"]).lower(), step


@pytest.mark.parametrize("first", ["make a note", "new note", "remind me", "add a goal"])
def test_a_second_bare_ask_is_an_ask_not_the_words(talk, first):
    chat = talk()
    chat.say(first)
    again = chat.say("add a task")
    assert not again["steps"] and again["text"].startswith("What is the task"), again


@pytest.mark.parametrize("reply", ["never mind", "what did I write this week?", "delete the groceries note"])
def test_a_reply_that_is_its_own_request_is_not_the_task(talk, reply):
    chat = talk()
    chat.say("add a task")
    got = chat.say(reply)
    assert not [s for s in got["steps"] if reply.lower() in str(s["arguments"]).lower()], got


@pytest.mark.parametrize("ask", ["what can you change?", "What can you change", "what can Atlas change in my notebook?"])
def test_typed_what_can_you_change_is_the_capability_answer(talk, ask):
    text = talk().say(ask)["text"]
    assert capability.asks(ask)
    assert "Atlas" in text and "Chat" in text and "tag notes" in text, text


@pytest.mark.parametrize("ask", ["what did you change?", "what changed this week"])
def test_asking_what_changed_still_lists_changes(talk, ask):
    assert not capability.asks(ask)
    assert "tag notes" not in talk().say(ask)["text"]


def test_a_verb_phrase_subject_reads_as_one(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in ("Owe Sam 20", "I owe Sam 20 for the concert tickets"):
        manager.create_entry(session, note)
    session.commit()
    text = Chat(client).say("what do i have about owe Sam 20?")["text"]
    assert "about owing Sam 20" in text and "about owe " not in text, text


@pytest.mark.parametrize("day_first,month_first", [
    ("16 to 22 December", "December 16 to 22"),
    ("16 to 22 December 2025.", "December 16 to 22, 2025."),
    ("between 3 and 5 May", "between May 3 and 5"),
    ("30 November to 2 December", "November 30 to December 2"),
])
def test_a_range_inside_one_month_is_said_in_one_date_order(day_first, month_first):
    assert realise.month_first_days(day_first) == month_first


def test_an_expired_card_loses_the_line_that_invites_a_press(client, session):
    from tessellate.api import routes_conversations as rc

    message = {"role": "assistant", "content": "Lined up. Delete the note “Gym”. Confirm when you are ready, or Cancel.\n\nOne more line.",
               "acts": [{"type": "act", "label": "Delete the note “Gym”", "consent_id": "gone", "notice": "x"}]}
    rc._hydrate_acts([message])
    assert message["acts"][0]["state"] == "expired"
    assert message["content"] == "One more line."


def test_the_part_lines_are_the_ones_a_reply_is_read_against():
    for kind in ("task", "goal"):
        ask = {"task": "add a task", "goal": "add a goal"}[kind]
        history = [{"question": ask, "answer": composer_suggest.reply(ask, [])["text"]}]
        assert composer_suggest.pending_kind(history) == kind
