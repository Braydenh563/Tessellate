"""A goal step with a day is a reminder (L-chat-292): the step keeps the reminder's id
(`GoalItem.reminder_id`), and ticking that reminder ticks the step, wherever it is ticked
from (the Reminders tab, a notification, Chat, the agent): one attribute event on
`Reminder.done`, so no tick path has to remember it."""

from __future__ import annotations

from sqlalchemy import event, select
from sqlalchemy.orm import Session, object_session

from tessellate.core.database import Goal, GoalItem, Reminder, utcnow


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


def has_reminder(session: Session, item_id: int) -> bool:
    """Whether a step has a reminder that is not in the bin."""
    row = session.get(GoalItem, item_id)
    held = session.get(Reminder, row.reminder_id) if row and row.reminder_id else None
    return held is not None and held.deleted_at is None


@event.listens_for(Reminder.done, "set")
def _tick_the_step(target: Reminder, value: bool, old: object, initiator: object) -> None:  # noqa: ARG001
    session = object_session(target)
    if value is not True or old is True or session is None or target.id is None:
        return
    with session.no_autoflush:
        for item in session.scalars(select(GoalItem).where(GoalItem.reminder_id == target.id, GoalItem.done_at.is_(None))):
            item.done_at = utcnow()
