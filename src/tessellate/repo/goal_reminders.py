"""A goal step with a day is a reminder (L-chat-292): the step keeps the reminder's id
(`GoalItem.reminder_id`), and the two are one job. Ticking or reopening the reminder does the
same to the step, wherever that is done (the Reminders tab, a notification, Chat, the agent):
one attribute event on `Reminder.done`, so no path has to remember it. What is done to the
step reaches its reminder through `follow`, `renamed` and `taken_off`, called by `repo/goals.py`."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import event, select
from sqlalchemy.orm import Session, object_session

from tessellate.core import clock
from tessellate.core.database import Goal, GoalItem, Reminder, utcnow
from tessellate.entry.bin import including_binned
from tessellate.repo import reminders


def open_step(session: Session, text: str) -> tuple[Goal, GoalItem] | None:
    """The one unticked step of an open goal worded exactly `text` (case aside) that has no reminder yet, or None."""
    want = " ".join(str(text or "").split()).rstrip(".").casefold()
    if not want:
        return None
    rows = session.execute(
        select(Goal, GoalItem).join(GoalItem, GoalItem.goal_id == Goal.id)
        .where(Goal.kind == "goal", Goal.done_at.is_(None), GoalItem.done_at.is_(None), GoalItem.reminder_id.is_(None))
    ).all()
    hits = [(g, i) for g, i in rows if " ".join(i.text.split()).rstrip(".").casefold() == want]
    return hits[0] if len(hits) == 1 else None


def _same_words(one: str, other: str) -> bool:
    return " ".join(one.split()).casefold() == " ".join(other.split()).casefold()


def live(session: Session, item: GoalItem) -> Reminder | None:
    """The step's reminder, or None when it has none or that one is in the bin."""
    return reminders.find(session, item.reminder_id) if item.reminder_id else None


def due(session: Session, items: list[dict], ids: dict[int, int]) -> None:
    """Each open step of `items` (as `goals.shape` lists them) with a reminder still to ring says so, by the names a
    task uses: `reminder_id` and `due_at`. `ids` is step id to reminder id."""
    if not ids:
        return
    found = reminders.by_ids(session, list(ids.values()))
    for item in items:
        held = found.get(ids.get(item["id"], 0))
        if held is not None and held.deleted_at is None and not held.done and not item["done"]:
            item["reminder_id"], item["due_at"] = held.id, clock.aware_utc(held.due_at).isoformat()


def follow(session: Session, item: GoalItem, done: bool) -> None:
    """The step was ticked or unticked. One that repeats ends too: the step is done for good."""
    held = live(session, item)
    if held is not None and held.done != done:
        reminders.set_done(session, held, done)


def renamed(session: Session, item: GoalItem, old: str) -> None:
    """A reminder that said the step's old words says its new ones; words of its own stay."""
    held = live(session, item)
    if held is not None and _same_words(held.text, old):
        held.text = item.text


def taken_off(session: Session, item: GoalItem) -> int | None:
    """The step goes, and its reminder to the bin with it: the id, for the Undo, or None when there was none to take."""
    held = live(session, item)
    if held is None:
        return None
    reminders.move_to_bin(session, held)
    return held.id


def _of_goal(session: Session, goal: Goal) -> list[Reminder]:
    held = select(GoalItem.reminder_id).where(GoalItem.goal_id == goal.id, GoalItem.reminder_id.is_not(None))
    return list(session.scalars(select(Reminder).where(Reminder.id.in_(held))))


def _put_away(session: Session, rows: list[Reminder], at: datetime | None) -> int:
    for row in rows:
        reminders.move_to_bin(session, row)
        row.deleted_at = at
    return len(rows)


def goal_binned(session: Session, goal: Goal) -> int:
    """The goal went to the bin: the reminders of its steps go too, at its own time, by which `goal_restored` knows
    them from one put there by hand. How many."""
    return _put_away(session, [row for row in _of_goal(session, goal) if row.deleted_at is None], goal.deleted_at)


def goal_finished(session: Session, goal: Goal, before: datetime | None) -> None:
    """Finished with steps still open: their reminders would ring for work that is over, so they wait in the bin at the
    goal's finishing time. Reopened: those come back. `before` is when it was finished, None for an open goal."""
    if goal.done_at is not None and before is None:
        _put_away(session, [row for row in _of_goal(session, goal) if row.deleted_at is None and not row.done], goal.done_at)
    elif goal.done_at is None and before is not None:
        goal_restored(session, goal, before)


def goal_restored(session: Session, goal: Goal, binned_at: datetime | None) -> None:
    with including_binned(session):
        rows = [row for row in _of_goal(session, goal) if row.deleted_at is not None and row.deleted_at == binned_at]
    for row in rows:
        reminders.restore(session, row)


def put_back(session: Session, item: GoalItem, reminder_id: int | None) -> None:
    """A step's Undo: the reminder `taken_off` binned is out again and the step's. One gone for good, or another
    step's since, is left."""
    if not reminder_id or session.scalar(select(GoalItem.id).where(GoalItem.reminder_id == reminder_id)) is not None:
        return
    with including_binned(session):
        held = session.get(Reminder, reminder_id)
    if held is not None:
        reminders.restore(session, held)
        item.reminder_id = held.id


@event.listens_for(Reminder.done, "set")
def _tick_the_step(target: Reminder, value: bool, old: object, initiator: object) -> None:  # noqa: ARG001
    """`old` is not known for a row whose `done` was never read: ticking then ticks, as it always has."""
    session = object_session(target)
    if session is None or target.id is None or value is old or (value is False and old is not True):
        return
    at = utcnow() if value else None
    with session.no_autoflush:
        for item in session.scalars(select(GoalItem).where(GoalItem.reminder_id == target.id)):
            if (item.done_at is None) == value:
                item.done_at = at
