"""A job told as done, not done or called off the way people type it (L-chat-7963): no apostrophes, "n" for "and", other
words than the job's, and somebody else's doing. A blind tester's own sentences, on a notebook like theirs."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from tessellate.ai import told_done, told_undone
from tessellate.core.database import Entry, Reminder
from tessellate.entry import manager

LAUNCH = "# Harbor launch plan\n\n- [ ] Launch email\n- [ ] Store listing copy"
RACE = "# Race day checklist\n\n- [ ] Bib and pins the night before\n- [ ] Same breakfast as the long runs"
TOLD = "i told lena id send her the holiday pics by friday, and im waiting on tom for the budget"
REMINDERS = [
    ("Send the launch email to the team for review", "none"), ("Feed the starter", "daily"), ("Book the Alfa Pendular tickets (60 days ahead)", "none"),
    ("Long run, 14 km", "weekly"), ("Portfolio review for the designer role", "none"), ("Compare three home insurance quotes", "none"),
    ("Water the houseplants", "weekly"), ("Boiler service: mention the pressure", "none"), ("Dentist, 8:30", "none"),
    ("Renew the passport photos", "none"), ("Sourdough: refresh the starter jar", "none"), ("Half marathon registration closes", "none"),
]


@pytest.fixture
def chat(client, session, monkeypatch):
    """One conversation: each question is asked with the turns before it."""
    from tessellate.api import chat_service

    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    for text in (LAUNCH, RACE, TOLD):
        manager.create_entry(session, text)
    session.commit()
    for day, (text, repeats) in enumerate(REMINDERS, 1):
        made = client.post("/reminders", json={"text": text, "due_at": f"2099-01-{day:02}T09:00:00", "recurring": repeats})
        assert made.status_code < 300
    turns: list[dict] = []

    def ask(question: str) -> tuple[str, list[dict]]:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": turns[-6:]}) as reply:
            events = [json.loads(line) for line in reply.iter_lines() if line]
        said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
        turns.append({"question": question, "answer": said})
        session.expire_all()
        return said, events

    return ask


def _chips(events) -> list[str]:
    return [a for e in events if e["type"] == "offer" for a in e["offer"]["asks"]]


def _reminder(session, words: str) -> Reminder:
    session.expire_all()
    return session.query(Reminder).filter(Reminder.text.like(f"{words}%")).one()


@pytest.mark.parametrize(("said", "jobs"), [
    ("tom finally sent the budget over", ["The budget"]),
    ("got the budget off tom", ["The budget"]),
    ("gave lena her pics at lunch", ["Send the holiday pics"]),
    ("boiler guy came, mentioned the pressure to him", ["Boiler service"]),
    ("done the portfolio thing for the designer job", ["Portfolio review"]),
    ("registered for the half marathon yesterday", ["Half marathon registration"]),
    ("bib n pins are ready for race day", ["Bib and pins"]),
    ("watered the plants n sorted the passport pics", ["Water the houseplants", "Renew the passport photos"]),
    ("sent that launch email to the team btw", ["Launch email", "Send the launch email"]),
    ("take the launch email reminder off, already done it", ["Send the launch email"]),
    ("Sam booked the alfa pendular tickets for me so thats sorted", ["Book the Alfa Pendular"]),
])
def test_a_job_told_in_other_words_is_found(chat, said, jobs):
    answer, _ = chat(said)
    assert all(job in answer for job in jobs) and "done?" in answer, answer
    assert sum(name in answer for name in ("“Launch email”", *(text for text, _ in REMINDERS))) <= len(jobs), answer


@pytest.mark.parametrize("said", [
    "paid the harbor launch freelancer", "I bought a passport cover", "had a great run with the team", "I told my sister about the marathon",
    "the dentist was lovely", "I need to water the plants", "did the boiler guy come", "booked a table for dinner",
])
def test_what_no_job_is_about_is_never_offered(chat, said):
    answer, _ = chat(said)
    assert "Mark it done?" not in answer and "Mark both done?" not in answer, answer


def test_a_question_after_the_deed_is_kept_as_a_press(chat):
    answer, events = chat("finally fed the starter and did the sourdough jar refresh as well, anyway what else is left")
    assert "Feed the starter" in answer and "refresh the starter jar" in answer and "Mark both done?" in answer, answer
    assert "What else is left?" in _chips(events), _chips(events)


def test_a_long_run_on_message_is_still_read():
    long = "ok so today was a lot, had coffee with mum, then the bus was late so i walked, got home about four, tidied the kitchen a bit, sat down with a book for an hour or so, finally fed the starter, and that was more or less it for the day really"
    assert any(d.verb == "feed" for d in told_done.deeds(long))


def test_the_kind_of_row_picks_one_of_the_two(chat, session):
    chat("sent that launch email to the team btw")
    answer, _ = chat("no not the checklist, i meant the reminder")
    assert _reminder(session, "Send the launch email").done and "“Send the launch email" in answer, answer
    assert "- [ ] Launch email" in session.query(Entry).filter(Entry.content.like("# Harbor%")).one().content


@pytest.mark.parametrize("said", [
    "undo the plants one, i didnt actually water them", "wait i havent watered the plants", "untick the plants one", "i take it back, the plants arent watered",
])
def test_a_repeat_ticked_by_mistake_is_due_again_when_it_was(chat, session, said):
    was = _reminder(session, "Water the houseplants").due_at
    chat("watered the plants n sorted the passport pics")
    chat("yes both")
    assert _reminder(session, "Water the houseplants").due_at > was
    answer, _ = chat(said)
    #: An untick waits for a yes (owner, 2026-11-10).
    assert _reminder(session, "Water the houseplants").due_at > was and "Open it again?" in answer, answer
    chat("yes")
    assert _reminder(session, "Water the houseplants").due_at == was
    assert _reminder(session, "Renew the passport photos").done


@pytest.mark.parametrize("said", [
    "i changed my mind, the alfa pendular tickets arent booked after all", "actually i didnt book those alfa pendular tickets yet, put it back",
    "undo the alfa pendular one, i never booked it", "put the alfa pendular tickets back, not booked yet",
])
def test_a_tick_is_taken_back_in_quick_words(chat, session, said):
    chat("booked the alfa pendular tickets")
    chat("yes")
    assert _reminder(session, "Book the Alfa").done
    answer, _ = chat(said)
    assert _reminder(session, "Book the Alfa").done and "Open it again?" in answer, answer
    chat("yes")
    assert not _reminder(session, "Book the Alfa").done


@pytest.mark.parametrize(("said", "offered"), [
    ("actually no, I haven't called the vet yet, put it back", "remind you to call the vet tomorrow"),
    ("I didn't pay the water bill after all", "remind you to pay the water bill tomorrow"),
    ("the plumber hasn't been paid after all", "nothing to put back"),
])
def test_what_was_never_ticked_is_said_so_and_offered(chat, session, said, offered):
    """It was searched for: "two notes about no called vet yet back"."""
    answer, _ = chat(said)
    assert "Nothing about that was marked done" in answer and offered in answer, answer
    before = session.query(Reminder).count()
    if "remind you" in answer:
        chat("Remind me")
        assert session.query(Reminder).count() == before + 1


@pytest.mark.parametrize("said", ["undo the last change", "undo that", "undo the last one", "put the kettle back on the shelf", "untick the shopping"])
def test_an_undo_of_something_else_opens_no_job(session, chat, said):
    chat("booked the alfa pendular tickets")
    chat("yes")
    denial = told_undone.read(said)
    assert not denial or not denial.deed or not told_undone.reopened(session, denial, [], lambda n: "")


@pytest.mark.parametrize("said", ["got 2 of the 3 insurance quotes, one more to go", "done two out of three home insurance quotes", "i've got two of the insurance quotes so far, still need one more"])
def test_a_job_part_done_stays_open(chat, session, said):
    answer, _ = chat(said)
    assert "Compare three home insurance quotes" in answer and "stays open" in answer, answer
    assert not _reminder(session, "Compare three").done


@pytest.mark.parametrize("said", ["not doing the long run tmrw, knee is dodgy", "skip tomorrows long run", "im skipping the long run this week", "cant make the long run tomorrow", "giving the long run a miss"])
def test_a_repeat_called_off_is_skipped_once(chat, session, said):
    was = _reminder(session, "Long run").due_at
    answer, events = chat(said)
    assert "“Long run, 14 km”" in answer and answer.endswith("Skip this one?") and _chips(events) == ["Skip this one", "Take it off for good"], answer
    answer, events = chat("yes")
    row = _reminder(session, "Long run")
    assert row.due_at - was == timedelta(days=7) and not row.done and "skipped “long run, 14 km”" in answer.lower(), answer
    assert next(e for e in events if e["type"] == "act")["undo"]


def test_a_repeat_can_go_for_good(chat, session):
    chat("not doing the long run anymore")
    answer, _ = chat("take it off for good")
    assert session.query(Reminder).filter(Reminder.text.like("Long run%"), Reminder.deleted_at.is_(None)).count() == 0, answer


@pytest.mark.parametrize("said", ["cancel the dentist, not going", "im not going to the dentist after all", "not going to the dentist, too busy", "the dentist is cancelled", "the dentist got called off", "dentist is off"])
def test_a_job_called_off_is_taken_off_after_a_yes(chat, session, said):
    answer, events = chat(said)
    assert "“Dentist, 8:30”" in answer and answer.endswith("Take it off your list?"), answer
    chat("yes")
    assert session.query(Reminder).filter(Reminder.text.like("Dentist%"), Reminder.deleted_at.is_(None)).count() == 0


def test_a_job_called_off_and_a_no_keeps_it(chat, session):
    chat("cancel the dentist, not going")
    chat("no")
    assert not _reminder(session, "Dentist").deleted_at


@pytest.mark.parametrize("said", [
    "not doing great today", "I'm not going to lie, the dentist was scary", "skip the intro", "cancel my gym membership", "what if i skip the long run", "should i cancel the dentist",
    "not a fan of the dentist", "cancel that", "don't cancel the dentist", "I skipped lunch", "remind me to cancel the dentist",
])
def test_what_calls_nothing_off_is_not_read_so(chat, session, said):
    answer, _ = chat(said)
    assert "Take it off your list?" not in answer and "Skip this one?" not in answer, answer
