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

from tessellate.ai import event_times
from tessellate.api.downloads import attachment_headers
from tessellate.core import clock
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import utcnow
from tessellate.entry.manager_text import readable_content
from tessellate.repo import reminders as reminder_repo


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


def calendar_rule(rule: str, utc: bool = True) -> str:
    """A stored rule as a calendar takes it: its last day as a moment, the kind of value the event's start is."""
    return re.sub(r"(UNTIL=\d{8})(?=;|$)", r"\1T235959Z" if utc else r"\1T235959", rule)


def _as_kept(rule: str, start: datetime, day: int) -> str:
    """A rule said the way this app keeps it (RFC 5545 3.3.10 reads it otherwise): past the 28th a shorter month
    gets its last day, where a plain "the 31st" or 29 February skips it elsewhere; and a yearly rule names its month,
    without which "the 2nd Tuesday" is the year's and "the 5th" is every month's."""
    parts = dict(part.split("=", 1) for part in rule.split(";"))
    day = int(parts.get("BYMONTHDAY", day))
    short = "BYDAY" not in parts and (day > 28 if parts["FREQ"] == "MONTHLY" else (start.month, day) == (2, 29))
    if parts["FREQ"] == "YEARLY" and (short or "BYDAY" in parts or "BYMONTHDAY" in parts):
        parts["BYMONTH"] = str(start.month)
    elif parts["FREQ"] != "MONTHLY":
        return rule
    if short:
        parts["BYMONTHDAY"] = "-1" if day >= 31 or parts["FREQ"] == "YEARLY" else ",".join(map(str, range(28, day + 1))) + ";BYSETPOS=-1"
    return ";".join(f"{key}={value}" for key, value in parts.items())


def repeat_rule(reminder, utc: bool) -> str:  # noqa: ANN001
    """A reminder's RRULE as another calendar reads it, or "" for one that does not repeat. `utc` says whether the
    event's start is written as a moment, which its UNTIL must be too."""
    word = ICS_RRULE.get(reminder.recurring)
    rule = f"FREQ={word}" if word else reminder.recurring
    if not rule.startswith("FREQ="):
        return ""
    start = loaded_users_clock(clock.aware_utc(reminder.due_at))
    return calendar_rule(_as_kept(rule, start, reminder.repeat_day or start.day), utc=utc)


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
    till = end or reminder.due_at + timedelta(minutes=15)
    if reminder.recurring == "none":
        return [f"DTSTART:{ics_time(reminder.due_at)}", f"DTEND:{ics_time(till)}"]
    #: A repeat is at a time on the clock, not a moment: written with no zone ("floating", RFC 5545 3.3.5), another
    #: calendar keeps nine o'clock across a clock change, and the rule's days are the days the person meant.
    return [f"{name}:{loaded_users_clock(clock.aware_utc(at)):%Y%m%dT%H%M%S}" for name, at in (("DTSTART", reminder.due_at), ("DTEND", till))]


def _uid(reminder) -> str:  # noqa: ANN001
    return f"reminder-{reminder.id}@memorymap.local"


def _left_out(reminders: list) -> tuple[dict, dict]:
    """Each repeat's left-out days from its next time on: (the days to exclude, by series id), and (the series and day
    a moved time's own reminder stands for, by its id). A moved one no longer here, or changed past knowing, is a day
    excluded."""
    by_time = {(r.text, f"{clock.naive_utc(r.due_at):%Y%m%dT%H%M%SZ}"): r for r in reminders if r.recurring == "none"}
    excluded: dict[int, list] = {}
    stands_for: dict[int, tuple] = {}
    for series in reminders:
        if series.recurring == "none" or not series.skip_dates:
            continue
        first = loaded_users_clock(clock.aware_utc(series.due_at)).date()
        for day, moved in sorted(event_times.skipped(series.skip_dates).items()):
            if day <= first:
                continue
            here = by_time.get((series.text, moved))
            if here is not None and here.id not in stands_for:
                stands_for[here.id] = (series, day)
            else:
                excluded.setdefault(series.id, []).append(day)
    return excluded, stands_for


def _at(name: str, series, days: list) -> str:  # noqa: ANN001
    """`EXDATE` or `RECURRENCE-ID` for these days of a series, written as its DTSTART is (RFC 5545 3.8.4.4)."""
    start = ics_span(series)[0]
    if ";VALUE=DATE:" in start:
        return f"{name};VALUE=DATE:" + ",".join(f"{day:%Y%m%d}" for day in days)
    return f"{name}:" + ",".join(f"{day:%Y%m%d}T{start.rsplit('T', 1)[1]}" for day in days)


def ics_event(session: Session, reminder, stamp: str, excluded: list | None = None, stands_for: tuple | None = None) -> list[str]:
    lines = [
        "BEGIN:VEVENT",
        f"UID:{_uid(stands_for[0] if stands_for else reminder)}",
        #: A moved time of a series is the series' UID; this says which reminder it is here.
        *([_at("RECURRENCE-ID", stands_for[0], [stands_for[1]]), f"X-TESSELLATE-ID:{_uid(reminder)}"] if stands_for else []),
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
    rule = repeat_rule(reminder, utc=False)
    if rule and any(";VALUE=DATE:" in line for line in lines):
        rule = re.sub(r"(UNTIL=\d{8})T\d{6}", r"\1", rule)  # a day, as its DTSTART is
    if rule:
        lines.append(f"RRULE:{rule}")
        #: Past the 28th "monthly" and the rule for that day are written alike; this says which to read back.
        if reminder.recurring == "monthly":
            lines.append("X-TESSELLATE-REPEAT:monthly")
    if excluded:
        lines.append(_at("EXDATE", reminder, excluded))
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
    excluded, stands_for = _left_out(reminders)
    for reminder in reminders:
        lines += ics_event(session, reminder, stamp, excluded.get(reminder.id), stands_for.get(reminder.id))
    lines.append("END:VCALENDAR")
    body = "".join(ics_fold(line) for line in lines)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers=attachment_headers(filename),
    )
