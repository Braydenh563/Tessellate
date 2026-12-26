"""L-chat-292: "remind me about <step> friday" on a goal's step makes a reminder linked to the
step (a card that waits for Confirm, with an Undo), and ticking the reminder ticks the step.
A sentence that names no step stays the ordinary reminder."""
from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts
from tessellate.core.database import GoalItem, Reminder
from tessellate.repo import goals
from tests._clock import pin_clock

NOW = datetime(2026, 12, 2, 9, 0)  # a Wednesday


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _plan(session, sentence: str) -> dict:
    return acts.preview(session, acts.parse(sentence, NOW))


def _seed(session):
    goal = goals.create(session, "Finish Tessellate", items=[{"text": "Fix the graph"}, {"text": "Record the demo"}])
    session.commit()
    return goal


def _step(session, goal, text: str):
    return next(i for i in goals.items_of(session, goal.id) if i.text == text)


def test_a_step_with_a_day_becomes_a_linked_reminder_card(session):
    goal = _seed(session)
    planned = _plan(session, "remind me about Fix the graph friday")
    step = planned["card"]["steps"][0]
    assert step["name"] == "edit_goals" and step["arguments"]["action"] == "remind", planned
    assert "Finish Tessellate" in planned["line"], planned
    assert not session.query(Reminder).count(), "nothing is written before Confirm"
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    assert done["ok"], done
    reminder = session.query(Reminder).one()
    assert reminder.text == "Fix the graph" and reminder.due_at.date() == datetime(2026, 12, 4).date()
    assert _step(session, goal, "Fix the graph").reminder_id == reminder.id


def test_undo_takes_the_reminder_and_the_link_back(session):
    goal = _seed(session)
    planned = _plan(session, "remind me about Fix the graph friday")
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    acts.run(session, done["undo"])
    session.commit()
    assert not session.query(Reminder).filter(Reminder.deleted_at.is_(None)).count()
    assert _step(session, goal, "Fix the graph").reminder_id is None


def test_a_sentence_naming_no_step_stays_the_ordinary_reminder(session):
    _seed(session)
    step = _plan(session, "remind me about the dentist friday")["card"]["steps"][0]
    assert step["name"] == "set_reminder", step


def test_ticking_the_reminder_ticks_the_step(client, session):
    goal = _seed(session)
    acts.run(session, _plan(session, "remind me about Fix the graph friday")["card"]["steps"])
    session.commit()
    reminder = session.query(Reminder).one()
    done = client.post(f"/reminders/{reminder.id}/complete")
    assert done.status_code == 200
    session.expire_all()
    assert _step(session, goal, "Fix the graph").done_at is not None
    assert _step(session, goal, "Record the demo").done_at is None


def test_a_done_step_is_not_linked_again(session):
    goal = _seed(session)
    goals.update_item(session, goal.id, _step(session, goal, "Fix the graph").id, done=True)
    session.commit()
    assert _plan(session, "remind me about Fix the graph friday")["card"]["steps"][0]["name"] == "set_reminder"


def test_the_item_row_keeps_a_reminder_column():
    assert "reminder_id" in GoalItem.__table__.columns
