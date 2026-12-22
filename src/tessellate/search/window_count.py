"""The notes of a window of days: the filter `entries_between` reads, and a COUNT over it.

A list read through `limit` says how many it holds, not how many there are (L-general-468:
"You wrote 40 notes today" over 199). The pool a chat answer reads is capped; this counts
past the cap, never reading a row, so the answer can say the true number."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import Category, Entry
from tessellate.repo import memberships


def _midnight(day: date) -> datetime:
    """The day's first instant on the person's clock, as the rows keep one: a note written at 7 in the morning in
    Sydney was put on the day before (UTC), so "what did I write yesterday" left it out."""
    return clock.naive_utc(clock.on_users_zone(datetime.combine(day, time(0))))


def written_in(at: datetime | None, window: tuple[date, date]) -> bool:
    """Whether a stored moment falls in a window of the person's days."""
    return at is not None and _midnight(window[0]) <= clock.naive_utc(at) < _midnight(window[1] + timedelta(days=1))


def clauses(since: date, until: date, archived: bool = False, changed: bool = False) -> list:
    """The filter: live, non-private notes written (or, with `changed`, edited) from `since` to `until`, both days kept."""
    start, end = _midnight(since), _midnight(until + timedelta(days=1))
    made = (Entry.created_at >= start) & (Entry.created_at < end)
    in_window = or_(made, (Entry.edited_at >= start) & (Entry.edited_at < end)) if changed else made
    return [
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_private == False,  # noqa: E712
        Entry.is_draft == False,  # noqa: E712 - unfinished: no count and no list holds one
        in_window,
        Entry.archived_at.is_not(None) if archived else Entry.archived_at.is_(None),
    ]


def count_between(session: Session, since: date, until: date, archived: bool = False, changed: bool = False) -> int:
    """How many notes `entries_between` would return with no limit."""
    return int(session.scalar(select(func.count(Entry.id)).where(*clauses(since, until, archived, changed))) or 0)


def count_in_category(session: Session, name: str) -> int:
    """How many notes `search_manager._category_notes` would return for the category called `name`, with no limit."""
    cid = session.scalar(select(Category.id).where(func.lower(Category.name) == name.lower()))
    if cid is None:
        return 0
    live = (Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == False, Entry.archived_at.is_(None))  # noqa: E712
    return int(session.scalar(select(func.count(Entry.id)).where(*live, memberships.in_category(cid))) or 0)
