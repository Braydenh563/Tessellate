"""L-chat-952: Coach names a next step from open reminders, Analyst lists figures, no model."""

from __future__ import annotations

import json
from datetime import timedelta

from tessellate.ai import persona_jobs
from tessellate.core.database import Reminder
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock

import pytest


@pytest.fixture(autouse=True)
def _scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    pin_clock(monkeypatch, SUITE_NOW)


def _ask(client, question: str, persona: str) -> str:
    out = ""
    with client.stream("POST", "/chat/stream", json={"question": question, "persona": persona}) as r:
        for line in r.iter_lines():
            if line.strip():
                ev = json.loads(line)
                if ev["type"] == "answer":
                    out += ev["delta"]
    return out


def test_figures_lists_two_or_more_numbers_only() -> None:
    assert persona_jobs.figures("Rent is 900 a month. Bills are 120 a month. Nothing else.") == "Figures:\n- Rent is 900 a month.\n- Bills are 120 a month."
    assert persona_jobs.figures("Rent is 900 a month.") is None
    assert persona_jobs.figures("No numbers here at all.") is None


def test_next_step_picks_the_nearest_open_reminder_on_the_subject(session) -> None:
    now = SUITE_NOW.replace(tzinfo=None)
    session.add_all([
        Reminder(text="Replace the boiler filter", due_at=now + timedelta(days=9)),
        Reminder(text="Buy milk", due_at=now + timedelta(days=1)),
        Reminder(text="Boiler pressure check", due_at=now + timedelta(days=3)),
        Reminder(text="Boiler old job", due_at=now + timedelta(days=2), done=True),
    ])
    session.commit()
    line = persona_jobs.next_step(session, "Your boiler was serviced in March.", ["Boiler"], now)
    assert line is not None and line.startswith("Next step: Boiler pressure check")
    assert persona_jobs.next_step(session, "Your roof is fine.", ["Roof"], now) is None


def test_coach_answer_ends_with_a_next_step(client, session) -> None:
    manager.create_entry(session, "# Boiler\n\nThe boiler was serviced in March.", category_name="Home")
    session.add(Reminder(text="Replace the boiler filter", due_at=SUITE_NOW.replace(tzinfo=None) + timedelta(days=5)))
    session.commit()
    text = _ask(client, "what do my notes say about the boiler", "Coach")
    assert "March" in text
    assert text.rstrip().split("\n")[-1].startswith("Next step: Replace the boiler filter")
    assert "Next step" not in _ask(client, "what do my notes say about the boiler", "Atlas")
