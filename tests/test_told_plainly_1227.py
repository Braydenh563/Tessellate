"""A job told as done, not done or called off the way people type it (L-chat-7963): no apostrophes, "n" for "and", other
words than the job's, and somebody else's doing. A blind tester's own sentences, on a notebook like theirs."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import told_done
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
        assert client.post("/reminders", json={"text": text, "due_at": f"2099-01-{day:02}T09:00:00", "recurring": repeats}).status_code < 300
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
