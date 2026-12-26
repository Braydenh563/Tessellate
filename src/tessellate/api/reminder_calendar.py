"""Reminders and the calendar: the .ics file they leave in, and the calendar's end, refused in words, not a 500.

A due time on the calendar's last day, west of UTC, is in year 10000 once it
is UTC, and so is the next time of a repeat due in the last days. Neither can
be stored; both used to surface as an OverflowError from the database layer.
"""

from __future__ import annotations

import re

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Response
from sqlalchemy.orm import Session

from tessellate.ai import event_times, recognise_reminders
from tessellate.api.downloads import attachment_headers
from tessellate.core import clock
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import utcnow
from tessellate.entry.manager_text import readable_content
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


# --- .ics export (WORLD_CLASS_PLAN section 17, row 7) --------------------------
#
# The one way a reminder reaches a phone's calendar without a server in the
# middle: a file. Written by hand rather than with a library, because the
# format is small and the rules a calendar app is strict about are few and
# all here: CRLF line ends, lines folded at 75 octets (bytes, so a folded
# line never splits a UTF-8 character), backslash, `;`, `,` and newlines escaped, times
# in UTC with a `Z`, and a UID that stays the same across exports so a second
# import updates the event instead of duplicating it.

_ICS_PRIORITY = {"high": 1, "normal": 5, "low": 9}
ICS_RRULE = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY"}


def calendar_rule(rule: str) -> str:
    """A stored rule as a calendar takes it: its last day as a moment, the kind of value the event's start is."""
    return re.sub(r"(UNTIL=\d{8})$", r"\1T235959Z", re.sub(r";HOLIDAYS=[^;]*", "", rule))


#: How far ahead the holidays a repeat passes over are written into the file, for a repeat with no last day.
_HOLIDAY_YEARS = 3


def holiday_dates(reminder) -> list[str]:
    """`EXDATE` for the turns a public holiday takes out, `RDATE` for the working day that stands in: RRULE has no
    word for a holiday. Each is the start's own UTC clock on that turn's date, the instant a calendar works out."""
    rule = reminder.recurring
    if ";HOLIDAYS=" not in rule:
        return []
    start = clock.aware_utc(reminder.due_at).astimezone(timezone.utc)
    first = loaded_users_clock(reminder.due_at).replace(tzinfo=None)
    last = first.replace(year=first.year + _HOLIDAY_YEARS, day=min(first.day, 28))

    def turns(said: str) -> set:
        days, at = set(), first
        while True:
            at = recognise_reminders.next_occurrence(said, at, reminder.repeat_day or first.day)
            if at > last or recognise_reminders.past_end(said, at.date()):
                return days
            days.add(at.date())

    kept, raw = turns(rule), turns(re.sub(r";HOLIDAYS=[^;]*", "", rule))
    shift = start.date() - first.date()
    return [
        f"{name}:{','.join(f'{day + shift:%Y%m%d}T{start:%H%M%S}Z' for day in sorted(days))}"
        for name, days in (("EXDATE", raw - kept), ("RDATE", kept - raw))
        if days
    ]


def ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def ics_time(value: datetime) -> str:
    moment = clock.aware_utc(value)
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _event_details(session: Session, reminder) -> str:
    """The note's opening as an event's description, or "". A private note's
    words never leave in a file or a link: the calendar gets the reminder's
    own text and nothing of the note behind it."""
    if reminder.entry_id is None:
        return ""
    entry = reminder_repo.its_note(session, reminder)
    if entry is None or entry.is_deleted or entry.is_private:
        return ""
    return " ".join(readable_content(entry).split())[:280]


def ics_span(reminder) -> list[str]:
    """When it is. Whole days are written as days, whose end is the day after (RFC 5545 3.6.1), so another calendar draws them so."""
    end = reminder.end_at if reminder.kind == "event" else None
    if end:
        first, till = (loaded_users_clock(at).replace(tzinfo=None) for at in (reminder.due_at, end))
        if event_times.whole_day(first, till):
            return [f"DTSTART;VALUE=DATE:{first:%Y%m%d}", f"DTEND;VALUE=DATE:{till + timedelta(days=1):%Y%m%d}"]
    return [f"DTSTART:{ics_time(reminder.due_at)}", f"DTEND:{ics_time(end or reminder.due_at + timedelta(minutes=15))}"]


def ics_event(session: Session, reminder, stamp: str) -> list[str]:
    lines = [
        "BEGIN:VEVENT",
        f"UID:reminder-{reminder.id}@memorymap.local",
        f"DTSTAMP:{stamp}",
        *ics_span(reminder),
        f"SUMMARY:{ics_text(reminder.text)}",
        # The import tells an event's real end from a reminder's 15 minute stand-in by this (L-timeline-1720).
        f"X-TESSELLATE-KIND:{(reminder.kind or 'reminder').upper()}",
        f"PRIORITY:{_ICS_PRIORITY.get(reminder.priority, 5)}",
    ]
    opening = " ".join(filter(None, (reminder.description, _event_details(session, reminder))))
    if opening:
        lines.append(f"DESCRIPTION:{ics_text(opening)}")
    if reminder.location:
        lines.append(f"LOCATION:{ics_text(reminder.location)}")
    rule = ICS_RRULE.get(reminder.recurring)
    if rule:
        lines.append(f"RRULE:FREQ={rule}")
    elif reminder.recurring.startswith("FREQ="):
        lines.append(f"RRULE:{calendar_rule(reminder.recurring)}")
        lines += holiday_dates(reminder)
    if reminder.done:
        lines.append("STATUS:COMPLETED")
    lines += [
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{ics_text(reminder.text)}",
        f"TRIGGER:-PT{reminder.alert_minutes}M" if reminder.alert_minutes else "TRIGGER:PT0M",
        "END:VALARM",
        "END:VEVENT",
    ]
    return lines


def ics_response(session: Session, reminders: list, filename: str) -> Response:
    stamp = ics_time(utcnow())
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Tessellate//Reminders//EN", "CALSCALE:GREGORIAN"]
    for reminder in reminders:
        lines += ics_event(session, reminder, stamp)
    lines.append("END:VCALENDAR")
    body = "".join(ics_fold(line) for line in lines)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers=attachment_headers(filename),
    )
