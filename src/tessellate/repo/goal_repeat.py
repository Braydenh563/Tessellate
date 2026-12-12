"""A list that repeats (L-chat-303) and a goal's term (L-chat-304): the rules for both, over `Goal`.

A list set to repeat daily, weekly or monthly rolls over lazily, when it is next read (no background job):
every tick clears, every line stays (an unfinished one is carried into the new period, a finished one is the
routine again), and the period that ended is kept in `Goal.history` (a JSON list, newest last, capped) so it
can be viewed. Several missed periods are one history row: the list was last touched in that one. The day
comes from `core.clock.today`, so a test pins it. A term is a small fixed set; "" is none.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import Goal, GoalItem
from tessellate.repo import Invalid

REPEATS = ("daily", "weekly", "monthly")
#: Short is this week or month, medium this year, long is years, someday has no date. "" is none.
TERMS = ("short", "medium", "long", "someday")
#: A repeating list keeps this many past periods; the oldest go first.
MAX_HISTORY = 60


def start_of(repeat: str, day: date) -> str:
    """The first day of the period `day` is in: itself (daily), its Monday (weekly) or the 1st (monthly)."""
    if repeat == "weekly":
        day -= timedelta(days=day.weekday())
    elif repeat == "monthly":
        day = day.replace(day=1)
    return day.isoformat()


def check_repeat(value: str | None) -> str:
    text = str(value or "").strip().lower()
    if text and text not in REPEATS:
        raise Invalid("A list repeats daily, weekly or monthly.")
    return text


def check_term(value: str | None) -> str:
    text = str(value or "").strip().lower().replace(" term", "").replace("-term", "")
    if text and text not in TERMS:
        raise Invalid("A term is short, medium, long or someday.")
    return text


def set_repeat(goal: Goal, repeat: str) -> None:
    """Only a list repeats (a goal has a target day); turning it on starts the period today, off forgets the day, keeps the history."""
    if repeat and goal.kind != "list":
        raise Invalid("Only a list repeats; a goal has a target day.")
    goal.repeat = repeat
    goal.period_start = start_of(repeat, clock.today()) if repeat else ""


def restore(goal: Goal, period_start: str, history: list | None) -> None:
    """Put a deleted list's period and past periods back (its Undo); a day or a row that is not one is dropped."""
    if not goal.repeat:
        return
    try:
        date.fromisoformat(period_start or "")
        goal.period_start = period_start
    except ValueError:  # not a day: the list keeps the period start it was made with
        pass
    rows = [r for r in (history or []) if isinstance(r, dict) and "start" in r and "items" in r]
    goal.history = json.dumps(rows[-MAX_HISTORY:]) if rows else ""


def history_of(goal: Goal) -> list[dict]:
    try:
        rows = json.loads(goal.history or "[]")
    except ValueError:
        return []
    return rows if isinstance(rows, list) else []


def roll(session: Session, goal_id: int | None = None) -> int:
    """Roll every repeating list (or the one `goal_id`) whose period has ended; how many rolled."""
    query = select(Goal).where(Goal.repeat != "")
    if goal_id is not None:
        query = query.where(Goal.id == goal_id)
    today = clock.today()
    rolled = 0
    for goal in session.scalars(query):
        current = start_of(goal.repeat, today)
        if goal.period_start >= current:
            continue
        items = list(session.scalars(select(GoalItem).where(GoalItem.goal_id == goal.id).order_by(GoalItem.id)))
        if items:
            past = history_of(goal)
            past.append({"start": goal.period_start, "done": sum(1 for i in items if i.done_at), "total": len(items), "items": [{"text": i.text, "done": i.done_at is not None} for i in items]})
            goal.history = json.dumps(past[-MAX_HISTORY:])
        for item in items:
            item.done_at = None
        goal.period_start = current
        rolled += 1
    if rolled:
        session.flush()
    return rolled
