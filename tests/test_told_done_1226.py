"""Saying it is done ticks it (L-chat-7963): "I called the vet" with that job open, as a tick box, a promise, a plan or a
reminder, offers "Mark it done?"; the yes marks it everywhere, Undo opens all of it again, and nothing is ticked before."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import acts, promises, told_done
from tessellate.core.database import Entry, Reminder
from tessellate.entry import manager
from tessellate.repo import promises as marks

LIST = "# House list\n\n- [ ] call the plumber\n- [ ] buy stamps\n- [ ] book the car service"
VET = "I need to call the vet about Biscuit's tablets."
BUDGET = "I promised Priya I'd send the budget on Friday."
PHOTOS = "Tom promised to send me the photos from the trip."
SHED = "# Garden\n\nI want to repaint the shed this summer."


@pytest.fixture
def chat(client, session, monkeypatch):
    """One conversation: each question is asked with the turns before it."""
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    for text in (LIST, VET, BUDGET, PHOTOS, SHED):
        manager.create_entry(session, text)
    session.commit()
    client.post("/reminders", json={"text": "pay the plumber", "due_at": "2099-01-04T09:00:00"})
    turns: list[dict] = []

    def ask(question: str) -> tuple[str, list[dict]]:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": turns[-6:]}) as reply:
            events = [json.loads(line) for line in reply.iter_lines() if line]
        said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        turns.append({"question": question, "answer": said})
        session.expire_all()
        return said, events

    return ask


def _open(session) -> dict:
    """Every open job, however it is kept."""
    session.expire_all()
    book = promises.ledger(session)
    return {
        "boxes": session.query(Entry).filter(Entry.content.like("# House%")).one().content.count("[ ]"),
        "promises": sum(not p.closed for p in book.promises),
        "marks": len(marks.marks(session)),
        "reminders": session.query(Reminder).filter(Reminder.done.is_(False)).count(),
    }


def test_two_things_joined_by_and_the_are_both_marked(chat, session):
    """"I packed the tent and the torch" offered the tent alone: what followed "and the" was taken for more talk."""
    said, _ = chat("I bought the stamps and the car service")
    assert "buy stamps" in said, said
    manager.create_entry(session, "# Packing\n\n- [ ] tent\n- [ ] torch\n- [ ] kettle")
    session.commit()
    said, events = chat("I packed the tent and the torch")
    assert "tent" in said and "torch" in said and "kettle" not in said and "Mark both done?" in said, said
    chat("yes")
    session.expire_all()
    assert session.query(Entry).filter(Entry.content.like("# Packing%")).one().content.count("[x]") == 2


def _chips(events) -> list[str]:
    return [a for e in events if e["type"] == "offer" for a in e["offer"]["asks"]]


SAID = [
    ("I called the vet", "Call the vet about Biscuit's tablets"),
    ("finally rang the vet!", "Call the vet about Biscuit's tablets"),
    ("just rang the vet, he said to come in at 3", "Call the vet about Biscuit's tablets"),
    ("I sent Priya the budget", "end the budget"),
    ("the budget is sent", "end the budget"),
    ("bought the stamps", "buy stamps"),
    ("stamps bought", "buy stamps"),
    ("done with the stamps", "buy stamps"),
    ("car service: booked", "book the car service"),
    ("got the car service booked", "book the car service"),
    ("I repainted the shed", "epaint the shed"),
    ("I paid the plumber", "pay the plumber"),
    ("Tom sent me the photos", "end me the photos"),
]


@pytest.mark.parametrize("said, job", SAID)
def test_a_thing_told_as_done_is_offered_and_the_yes_ticks_it_and_undo_opens_it(chat, session, said, job):
    before = _open(session)
    offered, events = chat(said)
    assert job in offered and offered.endswith("Mark it done?") and _chips(events)[0] == "Mark it done", offered
    assert _open(session) == before, "ticked before the yes"
    done, events = chat("yes")
    assert "icked off" in done and _open(session) != before, done
    card = next(e for e in events if e["type"] == "act")
    acts.run(session, card["undo"])
    assert _open(session) == before


def test_the_yes_takes_every_place_the_job_is_in(chat, session, client):
    note = manager.create_entry(session, "I promised Lena I'd return the ladder.\n\n- [ ] return the ladder to Lena")
    client.post("/reminders", json={"text": "return the ladder to Lena", "due_at": "2099-01-04T09:00:00", "entry_id": note.id})
    session.commit()
    before = _open(session)
    offered, _ = chat("I returned the ladder to Lena")
    assert offered.endswith("Mark it done?") and offered.count("still open") == 1, offered
    _, events = chat("yes please")
    after = _open(session)
    assert "[x] return the ladder" in session.get(Entry, note.id).content
    assert after["promises"] < before["promises"] and after["reminders"] < before["reminders"], after
    acts.run(session, next(e for e in events if e["type"] == "act")["undo"])
    assert _open(session) == before and "[ ] return the ladder" in session.get(Entry, note.id).content


@pytest.mark.parametrize("said", [
    "I didn't call the vet", "did I call the vet?", "I need to call the vet", "I will call the vet tomorrow", "I almost called the vet",
    "when did I call the vet?", "I forgot to buy stamps", "should I call the plumber", "which tasks are done", "what have I paid", "I bought a car",
    "I called Tom", "fixed costs", "set up a meeting with Tom", "put stamps on my list", "read the budget",
])
def test_what_is_not_done_is_never_offered_as_done(chat, session, said):
    before = _open(session)
    text, events = chat(said)
    assert "done?" not in text and "Mark it done" not in _chips(events), text
    assert _open(session) == before


def test_several_are_listed_and_some_can_be_picked(chat, session):
    offered, events = chat("bought stamps and booked the car service")
    assert "1. " in offered and "2. " in offered and offered.endswith("Mark both done?"), offered
    chat("only the second")
    note = session.query(Entry).filter(Entry.content.like("# House%")).one().content
    assert "[ ] buy stamps" in note and "[x] book the car service" in note


def test_two_that_fit_are_asked_about_and_a_bare_yes_picks_none(chat, session):
    manager.create_entry(session, "I need to call the vet about the bill.")
    session.commit()
    before = _open(session)
    offered, _ = chat("I called the vet")
    assert offered.endswith("Which one is done?"), offered
    asked, _ = chat("yes")
    assert "Which one" in asked and _open(session) == before, asked


def test_which_one_is_picked_by_a_word_of_it(chat, session):
    manager.create_entry(session, "I need to call the vet about the bill.")
    session.commit()
    chat("I called the vet")
    done, _ = chat("the one about the bill")
    assert "bill" in done and "icked off" in done, done


def test_both_can_be_had_the_tick_and_the_note(chat, session):
    said = "I rang the plumber about the leak and they said the boiler needs a new valve that costs 80 pounds"
    offered, events = chat(said)
    assert "Mark it done and save the note" in _chips(events), offered
    chat("Mark it done and save the note")
    assert session.query(Entry).filter(Entry.content == said).count() == 1
    assert "[x] call the plumber" in session.query(Entry).filter(Entry.content.like("# House%")).one().content


def test_the_note_alone_can_be_had(chat, session):
    before = _open(session)
    chat("I called the vet")
    chat("Save it as a note")
    assert _open(session) == before and session.query(Entry).filter(Entry.content == "I called the vet").count() == 1


def test_a_deed_no_job_is_about_is_said_so_and_kept_on_a_yes(chat, session):
    offered, _ = chat("I called my sister")
    assert offered == told_done.NONE_OPEN
    chat("yes")
    assert session.query(Entry).filter(Entry.content == "I called my sister").count() == 1


def test_tick_off_finds_a_promise_and_a_plan(chat):
    for said, job in (("tick off send Priya the budget", "end the budget"), ("tick off call the vet", "all the vet")):
        text, events = chat(said)
        card = next(e for e in events if e["type"] == "act")
        assert job in text and card["steps"][0]["name"] == "mark_job", text


def test_tick_off_what_is_on_no_list_offers_a_note(chat, session):
    text, _ = chat("tick off wash the dog")
    assert "found no" in text and text.endswith("Save it as a note?"), text
    chat("yes")
    assert session.query(Entry).filter(Entry.content == "Wash the dog: done").count() == 1


def test_a_job_told_twice_is_said_to_be_done(chat):
    chat("I bought the stamps")
    chat("yes")
    again, events = chat("I bought the stamps")
    assert "marked done already" in again and not _chips(events), again


def test_a_job_told_as_not_done_stands_and_a_reminder_is_offered(chat):
    text, events = chat("I haven't sent Priya the budget yet")
    assert "still open" in text and _chips(events) == ["Remind me to send the budget to Priya tomorrow at 9am"], text


def test_a_private_note_is_never_offered(chat, session):
    note = manager.create_entry(session, "I need to call the clinic.")
    note.is_private = True
    session.commit()
    text, _ = chat("I called the clinic")
    assert "clinic" not in text and "Mark it done" not in text, text


def test_a_told_fact_whose_only_subject_is_i_changes_no_note(chat, session):
    manager.create_entry(session, "I paid the plumber")
    session.commit()
    text, _ = chat("I finished the report")
    assert "plumber" not in text, text


@pytest.mark.parametrize("asked", ["did the export fix ship", "did Tom pay the rent", "got any jokes", "did my parcel come"])
def test_a_question_with_no_mark_is_not_a_thing_done(asked):
    assert not told_done.ends_a_job(asked)


TAKEN_BACK = [
    ("I called the vet", "I haven't called the vet after all"),
    ("I called the vet", "actually no, I haven't called them yet, put it back"),
    ("I called the vet", "oh wait, no I didn't"),
    ("I bought the stamps", "I haven't done it after all"),
    ("I bought the stamps", "sorry, the stamps aren't bought yet, open it again"),
    ("I sent Priya the budget", "actually I never sent the budget"),
    ("I repainted the shed", "my mistake, that's not done"),
    ("I bought the stamps", "scratch that, I still need to buy the stamps"),
    ("I paid the plumber", "put it back on the list please"),
]


@pytest.mark.parametrize(("told", "back"), TAKEN_BACK)
def test_a_job_taken_back_in_plain_words_is_open_again(chat, session, told, back):
    before = _open(session)
    chat(told)
    chat("yes")
    assert _open(session) != before
    ticked = _open(session)
    said, events = chat(back)
    #: Asked first since a review of 2026-12-27: it had opened at once, against the owner's rule that an untick waits.
    assert "is marked done. Open it again?" in said and _open(session) == ticked, said
    said, events = chat("yes")
    assert _open(session) == before, said
    assert any(e["type"] == "act" and e["undo"] for e in events)


def test_a_job_taken_back_later_with_no_cue_is_asked_about(chat, session):
    before = _open(session)
    chat("I called the vet")
    chat("yes")
    chat("what is on the house list?")
    said, events = chat("I haven't called the vet")
    assert "is marked done. Open it again?" in said and _chips(events)[0] == "Open it again", said
    assert _open(session) != before
    chat("yes")
    assert _open(session) == before


def test_of_two_taken_back_the_one_is_picked(chat, session):
    chat("I bought the stamps and booked the car service")
    chat("yes")
    said, events = chat("I haven't done it after all")
    assert "Which one is still to do?" in said and "All of them" in _chips(events), said
    chat("the second")
    note = session.query(Entry).filter(Entry.content.like("# House%")).one().content
    assert "- [x] buy stamps" in note and "- [ ] book the car service" in note


def test_a_no_with_nothing_told_done_before_it_opens_nothing(chat, session):
    chat("I called the vet")
    chat("yes")
    done = _open(session)
    chat("did Tom send the photos?")
    for said in ("no I didn't", "I haven't been to the gym", "I didn't like the film after all"):
        chat(said)
        assert _open(session) == done, said


def test_undo_that_takes_back_a_told_tick_and_says_which(chat, session):
    before = _open(session)
    chat("I called the vet")
    chat("yes")
    said, events = chat("undo that")
    assert _open(session) == before
    assert "Call the vet about Biscuit's tablets” is open again" in said and any(e["type"] == "act" for e in events), said
    assert "nothing to undo" in chat("undo that")[0]


def test_undo_that_after_another_turn_says_it_was_the_change_before(chat, session):
    before = _open(session)
    chat("I bought the stamps")
    chat("yes")
    chat("what did Tom promise?")
    said, _ = chat("undo that")
    assert _open(session) == before and said.startswith("Your last change was ") and "buy stamps" in said, said


@pytest.mark.parametrize("words", ["stuff done today", "work done yesterday?"])
def test_asking_what_was_done_is_not_telling_it(words):
    assert told_done.deeds(words) == [] and told_done.deeds("laundry done today")


def test_a_reminder_offered_for_a_job_with_no_verb_reads_as_one(chat, session):
    manager.create_entry(session, "# Packing\n\n- [ ] tent\n- [ ] my blue jacket\n- [ ] Mum's present\n- [ ] renew passport")
    session.commit()
    for said, wanted in (("I haven't packed the tent yet", "Remind me about the tent tomorrow at 9am"),
                         ("I haven't packed my blue jacket yet", "Remind me about my blue jacket tomorrow at 9am"),
                         ("I haven't wrapped Mum's present yet", "Remind me about Mum's present tomorrow at 9am"),
                         ("I haven't renewed my passport yet", "Remind me to renew passport tomorrow at 9am")):
        assert _chips(chat(said)[1]) == [wanted]
@pytest.mark.parametrize("asked", ["finished reminders as a table", "completed goals from last month", "finished tasks this week", "stuff done today", "work done yesterday"])
def test_a_set_of_finished_rows_is_looked_for_not_told(asked):
    assert not told_done.deeds(asked), asked


@pytest.mark.parametrize("told", ["finished the reminders", "bought stamps", "I finished the accounts"])
def test_a_deed_is_still_told(told):
    assert told_done.deeds(told), told


@pytest.mark.parametrize("said", ["complete all overdue reminders", "complete the tax form", "I finished everything on my list", "done everything on the garden list"])
def test_an_order_and_a_whole_list_are_not_one_job_told_as_done(said):
    assert told_done.deeds(said) == []


@pytest.mark.parametrize("said", ["the tax form is complete", "I completed the tax form", "completed the tax form"])
def test_a_thing_completed_still_is(said):
    assert len(told_done.deeds(said)) == 1
