"""Composer audit 2026-12-12 row 2 (L-chat-471): "what is cloud computing"
was answered by a dated timetable line ("Three, from your Exam timetable
note: 24 November, 9am and Hall B."), not the note that starts "Cloud
computing is the delivery of computing services". Fixed clock."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat

DEFINES = "# Cloud computing\n\nCloud computing is the delivery of computing services over the internet. IaaS rents servers."
TIMETABLE = "# Exam timetable\n\n- Cloud computing: 24 November, 9am, Hall B\n- Databases: 27 November, 2pm, Hall C"


def test_what_is_x_leads_with_the_note_that_says_what_it_is(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, TIMETABLE, "Uni", tags=["exams"])
    manager.create_entry(session, DEFINES, "Uni", tags=["cloud"])
    session.commit()
    said = _chat(client, "what is cloud computing")["text"]
    assert "delivery of computing services" in said, said
    assert not said.startswith("Three"), said


def _seed(session, *rows):
    for category, tag, body in rows:
        manager.create_entry(session, body, category, tags=[tag])
    session.commit()


def test_when_are_my_exams_names_the_first_exam_as_it_names_the_rest(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session, ("Uni", "exams", TIMETABLE), ("Journal", "uni", "Stressed about the exam and the report landing in the same week."))
    said = _chat(client, "when are my exams")["text"]
    assert "Cloud computing on 24 November" in said, said
    assert "Databases" in said and "Stressed" not in said, said


def test_budget_and_a_person_lead_with_their_own_note(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(
        session,
        ("Travel", "japan", "# Japan trip\n\nBudget $4,500. Flights booked."),
        ("Money", "budget", "# Monthly budget\n\nRent 1520. Groceries 400. Gym 45. Phone 30. Eating out 240."),
        ("Work", "standup", "# Standup notes\n\nNeed to send the Q4 report draft to Dana by Wednesday."),
        ("Work", "dana", "# 1:1 with Dana\n\nDana asked for a plan by 20 December. Dana said the launch slips to January."),
    )
    assert "Rent 1520" in _chat(client, "what is my budget")["text"]
    assert "launch slips to January" in _chat(client, "what did Dana say")["text"]
