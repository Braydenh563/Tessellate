"""Reminders at the end of the calendar: refused in words, not a 500.

A due time on the calendar's last day, west of UTC, is in year 10000 once it
is UTC, and so is the next time of a repeat due in the last days. Neither can
be stored; both used to surface as an OverflowError from the database layer.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.repo import reminders as reminder_repo


def reject_if_off_the_calendar(due_at: datetime | None) -> None:
    """Refuse a due time whose UTC instant is past year 9999, before the store fails on it."""
    if due_at is None or due_at.tzinfo is None:
        return
    try:
        due_at.astimezone(timezone.utc)
    except OverflowError as exc:
        raise HTTPException(
            status_code=422, detail="That date is past the end of the calendar. Pick an earlier one."
        ) from exc


def complete_or_refuse(session: Session, reminder, tz_offset_minutes: int) -> None:
    """`reminder_repo.complete`, with a next time in year 10000 refused and the reminder left as it was."""
    try:
        reminder_repo.complete(session, reminder, tz_offset_minutes)
    except (ValueError, OverflowError) as exc:
        session.rollback()
        raise HTTPException(
            status_code=422, detail="The next time is past the end of the calendar. Pick an earlier one."
        ) from exc


def same_instant(text: str, stored: datetime) -> bool:
    """Whether the sent time is the stored due time; an unreadable one is not (409, not a guess)."""
    try:
        sent = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return False
    utc = lambda d: (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)  # noqa: E731
    return utc(sent) == utc(stored)


def ics_fold(line: str) -> str:
    """One content line, folded at 75 octets with CRLF + space."""
    out: list[str] = []
    current = ""
    size = 0
    for char in line:
        width = len(char.encode("utf-8"))
        # 75 on the first line; continuation lines start with a space, which
        # counts, so their text gets 74.
        if size + width > (75 if not out else 74):
            out.append(current)
            current, size = "", 0
        current += char
        size += width
    out.append(current)
    return "\r\n ".join(out) + "\r\n"
