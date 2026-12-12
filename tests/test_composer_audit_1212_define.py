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
