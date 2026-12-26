"""Reminders and the calendar: the .ics file they leave in, and the calendar's end, refused in words, not a 500.

A due time on the calendar's last day, west of UTC, is in year 10000 once it
is UTC, and so is the next time of a repeat due in the last days. Neither can
be stored; both used to surface as an OverflowError from the database layer.
"""

from __future__ import annotations

import os
import re

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, Response
from sqlalchemy.orm import Session

from tessellate.ai import event_times, recognise_reminders
from tessellate.ai.repeat_exceptions import APP_ONLY
from tessellate.api.downloads import attachment_headers
from tessellate.core import clock, deps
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
# in UTC with a `Z` (a repeat's on the person's own clock, with its time zone), and a UID that stays the same across exports so a second
# import updates the event instead of duplicating it.

_ICS_PRIORITY = {"high": 1, "normal": 5, "low": 9}
ICS_RRULE = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY"}


_APP_PARTS = re.compile(rf";(?:{'|'.join(APP_ONLY)})=[^;]*")


def repeat_zone() -> ZoneInfo | None:
    """The zone a repeat's days are counted in: the saved one, else this machine's. A rule's weekdays and months are
    the person's, so its times are written on that clock, not UTC's. None for UTC, or a machine that names no zone."""
    name = str(deps.get_config().get_preference("timezone", "") or "").strip()
    if not name:
        name = os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]
    if name.removeprefix("Etc/") in ("", "UTC"):
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


def calendar_repeat(reminder, zone: ZoneInfo | None, whole_day: bool = False) -> str:
    """The stored repeat as a calendar's RRULE value, or "". Its last day is the kind of value the event's start is:
    a date for a whole day, else that day's end in the person's zone, said in UTC (RFC 5545 3.3.10)."""
    if word := ICS_RRULE.get(reminder.recurring):
        return f"FREQ={word}"
    if not reminder.recurring.startswith("FREQ="):
        return ""
    rule = _APP_PARTS.sub("", reminder.recurring)
    if whole_day or not (last := re.search(r"UNTIL=(\d{8})$", rule)):
        return rule
    end = datetime.strptime(last[1], "%Y%m%d").replace(hour=23, minute=59, second=59, tzinfo=zone or timezone.utc)
    return f"{rule[:last.start()]}UNTIL={ics_time(end)}"


def _clock_time(value: datetime, zone: ZoneInfo | None) -> str:
    """";TZID=...:local" or ":UTC Z", the tail of a time property."""
    if zone is None:
        return f":{ics_time(value)}"
    return f";TZID={zone.key}:{clock.aware_utc(value).astimezone(zone):%Y%m%dT%H%M%S}"


#: How far ahead a zone's clock changes are written out, past the later of today and the first turn.
_ZONE_YEARS = 20


@lru_cache(maxsize=16)
def zone_lines(zone: ZoneInfo, first_year: int, last_year: int) -> tuple[str, ...]:
    """The `VTIMEZONE` a `TZID` points at: every clock change between the two years, listed as dates."""
    def offset(at: datetime) -> timedelta:
        return at.astimezone(zone).utcoffset()

    found: dict[tuple, list[str]] = {}

    def change(at: datetime, before: timedelta) -> None:
        local = at.astimezone(zone)
        kind = "DAYLIGHT" if local.dst() else "STANDARD"
        found.setdefault((kind, before, local.utcoffset(), local.tzname()), []).append(f"{at + before:%Y%m%dT%H%M%S}")

    at = datetime(first_year, 1, 1, tzinfo=timezone.utc)
    change(at, offset(at))
    while at.year <= last_year:
        after = at + timedelta(days=1)
        if offset(after) != offset(at):
            low, high = at, after
            while high - low > timedelta(minutes=1):
                middle = low + timedelta(minutes=(high - low) // timedelta(minutes=2))
                low, high = (middle, high) if offset(middle) == offset(at) else (low, middle)
            change(high, offset(at))
        at = after

    def said(by: timedelta) -> str:
        minutes = int(by.total_seconds()) // 60
        return f"{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02d}{abs(minutes) % 60:02d}"

    lines = ["BEGIN:VTIMEZONE", f"TZID:{zone.key}"]
    for (kind, before, now, name), times in found.items():
        lines += [f"BEGIN:{kind}", f"DTSTART:{times[0]}", *([f"RDATE:{','.join(times[1:])}"] if times[1:] else []),
                  f"TZOFFSETFROM:{said(before)}", f"TZOFFSETTO:{said(now)}", f"TZNAME:{name}", f"END:{kind}"]
    return (*lines, "END:VTIMEZONE")


#: How far ahead the holidays a repeat passes over are written into the file, for a repeat with no last day.
_HOLIDAY_YEARS = 3


def holiday_dates(reminder, zone: ZoneInfo | None) -> list[str]:
    """`EXDATE` for the turns a public holiday takes out, `RDATE` for the working day that stands in: RRULE has no
    word for a holiday. Each is written the way the start is, at its clock on that turn's date."""
    rule = reminder.recurring
    if not _APP_PARTS.search(rule):
        return []
    first = loaded_users_clock(reminder.due_at).replace(tzinfo=None)
    last = first.replace(year=first.year + _HOLIDAY_YEARS, day=min(first.day, 28))

    def turns(said: str) -> set:
        days, at = set(), first
        while True:
            at = recognise_reminders.next_occurrence(said, at, reminder.repeat_day or first.day)
            if at > last or recognise_reminders.past_end(said, at.date()):
                return days
            days.add(at.date())

    kept, raw = turns(rule), turns(_APP_PARTS.sub("", rule))
    if zone is None:  # the start's UTC clock, on the UTC date each local turn falls on
        start = clock.aware_utc(reminder.due_at).astimezone(timezone.utc)
        head, shift, stamp = ":", start.date() - first.date(), f"T{start:%H%M%S}Z"
    else:
        head, shift, stamp = f";TZID={zone.key}:", timedelta(), f"T{first:%H%M%S}"
    return [
        f"{name}{head}{','.join(f'{day + shift:%Y%m%d}{stamp}' for day in sorted(days))}"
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


def ics_span(reminder, zone: ZoneInfo | None = None) -> list[str]:
    """When it is. Whole days are written as days, whose end is the day after (RFC 5545 3.6.1), so another calendar draws them so."""
    end = reminder.end_at if reminder.kind == "event" else None
    if end:
        first, till = (loaded_users_clock(at).replace(tzinfo=None) for at in (reminder.due_at, end))
        if event_times.whole_day(first, till):
            return [f"DTSTART;VALUE=DATE:{first:%Y%m%d}", f"DTEND;VALUE=DATE:{till + timedelta(days=1):%Y%m%d}"]
    return [f"DTSTART{_clock_time(reminder.due_at, zone)}", f"DTEND{_clock_time(end or reminder.due_at + timedelta(minutes=15), zone)}"]


def ics_event(session: Session, reminder, stamp: str, zone: ZoneInfo | None) -> list[str]:
    zone = zone if reminder.recurring in ICS_RRULE or reminder.recurring.startswith("FREQ=") else None
    span = ics_span(reminder, zone)
    lines = [
        "BEGIN:VEVENT",
        f"UID:reminder-{reminder.id}@memorymap.local",
        f"DTSTAMP:{stamp}",
        *span,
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
    if rule := calendar_repeat(reminder, zone, whole_day=span[0].startswith("DTSTART;VALUE=DATE")):
        lines.append(f"RRULE:{rule}")
        lines += holiday_dates(reminder, zone)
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
    zone = repeat_zone()
    events: list[str] = []
    for reminder in reminders:
        events += ics_event(session, reminder, stamp, zone)
    if zone and (starts := [int(line.rpartition(":")[2][:4]) for line in events if line.startswith("DTSTART;TZID=")]):
        lines += zone_lines(zone, min(starts) - 1, max(*starts, utcnow().year) + _ZONE_YEARS)
    lines += events
    lines.append("END:VCALENDAR")
    body = "".join(ics_fold(line) for line in lines)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers=attachment_headers(filename),
    )
