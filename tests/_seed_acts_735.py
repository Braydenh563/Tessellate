"""The golf notebook the composer-acts rows (L-chat-732 to 764) are read on: a few notes, a goal with two steps, a document and three
reminders, the clock fixed at Sunday 20 December 2026, 10:00. `turns` runs a chat the way the page does: each next turn carries the
turn before it with its frame."""

from __future__ import annotations

from datetime import datetime

from tests.test_chat_quiz_route_l283 import _chat

NOW = datetime(2026, 12, 20, 10, 0)

NOTES = [
    ("2026-11-22T10:00", "Hobbies", ["golf"], "Golf lesson with Sam on Saturday. Practise the swing."),
    ("2026-12-01T10:00", "Hobbies", ["golf"], "Chess club: nothing on until January."),
    ("2026-12-02T10:00", "Health", ["gym"], "Gym routine: squats, bench, rows."),
    ("2026-12-05T10:00", "Personal", ["me"], "My handicap is 24."),
    ("2026-12-06T10:00", "Travel", ["trip"], "Trip to Lisbon: Sam and Tom are going. Book flights."),
    ("2026-12-07T10:00", "Uni", ["exam"], "Accounting exam on 12 January at 9am."),
    ("2026-12-08T10:00", "Health", ["sleep"], "Slept 7 hours."),
]
REMINDERS = [
    ("Book golf lesson with Sam", "2027-01-01T09:00"),
    ("Submit database assignment 2", "2026-12-23T09:00"),
    ("Email the club", "2026-12-21T09:00"),
    ("Call Priya about the venue", "2026-12-22T09:00"),
]


def seed(session) -> None:
    from tessellate.core.database import Document, Goal, GoalItem, Reminder
    from tessellate.entry import manager

    for made, category, tags, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    goal = Goal(title="Golf", kind="goal")
    session.add(goal)
    session.flush()
    for text in ("fix the driver slice", "book lessons"):
        session.add(GoalItem(goal_id=goal.id, text=text))
    session.add(Document(title="Car comparison", content="Civic vs Golf"))
    for text, due in REMINDERS:
        session.add(Reminder(text=text, due_at=datetime.fromisoformat(due), done=False, created_at=datetime(2026, 12, 1)))
    session.commit()


def turns(client, *said: str) -> list[dict]:
    """Each message in order as one chat; returns the events of every turn (`text` is the answer)."""
    history: list[dict] = []
    out = []
    for question in said:
        events = _chat(client, question, history)
        frame = (events.get("frame") or [{}])[0].get("frame")
        turn = {"question": question, "answer": events["text"], **({"frame": frame} if frame else {})}
        card = (events.get("card") or events.get("pending") or [{}])[0]
        if card.get("label"):
            turn["pending_act"] = card["label"]
        history.append(turn)
        out.append(events)
    return out
