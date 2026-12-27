"""What told jobs must leave alone (a review of L-chat-7963): a job that shares a word with what was called off, a tick
taken back only when it is that job's, and a question that ends an errand."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import told_done, told_need, told_off
from tessellate.entry import manager

JOBS = ["renew the bus pass", "wash the car", "return the library books", "email the landlord", "pay the council tax",
        "water the allotment", "book the boiler service", "Dentist appointment on Friday", "Long run, 14 km", "go to the gym"]


@pytest.fixture
def ask(client, session, monkeypatch):
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    note = manager.create_entry(session, "# Todo\n\n" + "\n".join(f"- [ ] {j}" for j in JOBS))
    session.commit()

    def turn(question, tick=False):
        note.content = note.content.replace("[ ]", "[x]") if tick else note.content
        session.commit()
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False}) as sent:
            events = [json.loads(line) for line in sent.iter_lines() if line]
        session.expire_all()
        return "".join(e.get("delta", "") for e in events if e["type"] == "answer")

    turn.note = note
    return turn


@pytest.mark.parametrize("said", [
    "the bus was cancelled so I walked", "I'm not doing the washing up", "not going to the library today", "the landlord has cancelled",
    "the council is off", "the car is off", "the boiler is off", "not doing the books tonight", "the service was cancelled",
])
def test_a_call_off_is_no_job_that_only_shares_a_word(ask, said):
    assert "off your list" not in ask(said)


@pytest.mark.parametrize(("said", "job"), [
    ("the dentist is cancelled", "Dentist appointment"), ("not doing the run tomorrow, knee is dodgy", "Long run"), ("not going to the gym", "go to the gym"),
    ("not doing the car wash", "wash the car"), ("scrap the council tax", "pay the council tax"),
])
def test_a_call_off_of_the_job_itself_is_asked_about(ask, said, job):
    answer = ask(said)
    assert job in answer and "Take it off your list?" in answer


@pytest.mark.parametrize("said", [
    "no, I didn't water my allotment neighbour's beans", "oh no, I didn't email the landlord's wife", "wait, I haven't returned Marco's library books",
    "actually I never washed a car like that", "oops, I didn't pay the council tax for mum",
])
def test_a_tick_is_not_taken_back_for_other_words(ask, said):
    ask(said, tick=True)
    assert "[ ]" not in ask.note.content


@pytest.mark.parametrize("said", [
    "oh no, I didn't email the landlord", "wait, I haven't actually washed the car yet", "actually I never paid the council tax", "put the landlord one back",
])
def test_a_tick_is_taken_back_only_after_a_yes(ask, said):
    assert "Open it again?" in ask(said, tick=True)
    assert "[ ]" not in ask.note.content


@pytest.mark.parametrize("said", [
    "I need to ring the optician, what did I say it was about", "I have to call Sam, when is he free", "I need to pay the plumber, how much was it",
    "I must email Ana, what's her address",
])
def test_an_errand_that_ends_in_a_question_is_a_question(said):
    import datetime

    assert told_need.read(said, datetime.datetime(2026, 12, 27, 9)) is None


def test_an_errand_that_holds_a_when_is_still_one():
    import datetime

    assert told_need.read("I need to ask Sam when the shop opens", datetime.datetime(2026, 12, 27, 9))


@pytest.mark.parametrize("said", [
    "lol I watered myself instead of the allotment", "did anyone email the landlord", "did someone pay the council tax", "get the boiler service booked",
    "washed the dog rather than the car", "I emailed my sister about the landlord",
])
def test_what_was_not_done_is_not_offered_as_done(ask, said):
    assert "Mark it done" not in ask(said)


def test_the_deed_done_instead_is_still_read():
    assert [d.verb for d in told_done.deeds("I emailed the landlord instead of calling")] == ["email"]
    assert told_done.deeds("did another load of washing")
    assert told_off.read("the dentist is cancelled")


@pytest.mark.parametrize(("turns", "due"), [
    (["I watered the houseplants", "yes", "wait, I haven't watered the houseplants", "yes"], 7),
    (["I watered the houseplants", "yes", "oh wait, no I didn't", "yes"], 7),
    (["not doing the houseplants watering this week", "yes"], 14),
])
def test_a_yes_finds_the_reminder_the_app_linked(client, session, monkeypatch, turns, due):
    """The app sends its answers back with a link on each reminder's name, and a yes then found no job of that name."""
    import datetime

    from tessellate.api import chat_named_links, chat_service
    from tessellate.core.database import Reminder

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    session.add(Reminder(text="Water the houseplants", due_at=datetime.datetime(2099, 1, 7, 9), recurring="weekly"))
    session.commit()
    history = []
    for question in turns:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": history}) as sent:
            events = [json.loads(line) for line in sent.iter_lines() if line]
        session.expire_all()
        said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        history.append({"question": question, "answer": chat_named_links.link_names(session, said)})
    assert any("](#/reminders/" in turn["answer"] for turn in history), history
    assert session.query(Reminder).one().due_at.day == due, history


def test_a_title_ends_no_sentence():
    """"I emailed Dr. Hughes" was read as "I emailed Dr." and then "Hughes"."""
    from tessellate.ai import told_done

    assert told_done._told("I emailed Dr. Hughes about the scan.") == ["I emailed Dr. Hughes about the scan."]
    assert told_done._told("I paid the vet; I emailed Tom. I rang Ana") == ["I paid the vet;", "I emailed Tom.", "I rang Ana"]
