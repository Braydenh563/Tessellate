"""The notes of a window of days: the filter `entries_between` reads, and a COUNT over it.

A list read through `limit` says how many it holds, not how many there are (L-general-468:
"You wrote 40 notes today" over 199). The pool a chat answer reads is capped; this counts
past the cap, never reading a row, so the answer can say the true number."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import Category, Entry
from tessellate.repo import memberships


def clauses(since: date, until: date, archived: bool = False, changed: bool = False) -> list:
    """The filter: live, non-private notes written (or, with `changed`, edited) from `since` to `until`, both days kept."""
    start = datetime.combine(since, time(0))
    end = datetime.combine(until + timedelta(days=1), time(0))
    made = (Entry.created_at >= start) & (Entry.created_at < end)
    in_window = or_(made, (Entry.edited_at >= start) & (Entry.edited_at < end)) if changed else made
    return [
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_private == False,  # noqa: E712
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
