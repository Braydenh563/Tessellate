"""Reminders and the calendar: the .ics file they leave in, and the calendar's end, refused in words, not a 500.

A due time on the calendar's last day, west of UTC, is in year 10000 once it
is UTC, and so is the next time of a repeat due in the last days. Neither can
be stored; both used to surface as an OverflowError from the database layer.
"""

from __future__ import annotations

import re

from datetime import date, timedelta

from fastapi import HTTPException, Response
from sqlalchemy.orm import Session

from tessellate.ai import event_times
from tessellate.ai.recognise_rules import NoDayLeft, _rule_parts, next_occurrence
from tessellate.api.calendar_zones import Written, utc_stamp, zone_lines
from tessellate.api.downloads import attachment_headers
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
# line never splits a UTF-8 character), backslash, `;`, `,` and newlines escaped, a one-off's
# times in UTC with a `Z` and a repeat's in its zone (`calendar_zones`), and a UID that stays the same across exports so a second
# import updates the event instead of duplicating it.

_ICS_PRIORITY = {"high": 1, "normal": 5, "low": 9}
ICS_RRULE = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY"}


def _say_month_end(parts: dict, first: date, day_of_month: int | None) -> None:
    """A day some months lack, said as the last of the days up to it."""
    day = int(parts.get("BYMONTHDAY", 0))
    if "BYDAY" not in parts and parts["FREQ"] in ("MONTHLY", "YEARLY"):
        day = day or day_of_month or first.day
    upto = ",".join(map(str, range(28, day + 1)))
    if parts["FREQ"] == "MONTHLY" and day > 28:
        parts.update(BYMONTHDAY=upto, BYSETPOS="-1")
    elif parts["FREQ"] == "YEARLY" and day == 29 and first.month == 2:
        parts.update(BYMONTH="2", BYMONTHDAY=upto, BYSETPOS="-1")


def calendar_repeat(rule: str, first: date, day_of_month: int | None = None, written: Written | None = None) -> str:
    """A stored repeat ("monthly", or a rule) first due on `first` as a calendar takes it, "" for none. Its last day is
    a moment, the kind of value the event's start is. A day some months lack (the 29th to the 31st, 29 February) is
    said as the last of the days up to it, or a calendar skips the short months; months left out are BYMONTH. What
    else is left out has no RRULE part: `ics_exceptions`."""
    head = ICS_RRULE.get(rule)
    rule = f"FREQ={head}" if head else rule
    if not rule.startswith("FREQ="):
        return ""
    parts = _rule_parts(rule)
    _say_month_end(parts, first, day_of_month)
    out = [int(t[1:]) for t in parts.pop("X-SKIP", "").split(",") if t.startswith("M")]
    if out:
        parts["BYMONTH"] = ",".join(str(m) for m in range(1, 13) if m not in out)
    if last := parts.pop("UNTIL", None):
        parts["UNTIL"] = written.until(last) if written else f"{last}T235959Z"
    return ";".join(f"{k}={v}" for k, v in parts.items())


def ics_exceptions(rule: str, written: Written, day_of_month: int | None = None) -> list[str]:
    """EXDATE (and, for a working day moved off a holiday, RDATE) lines for the days and holidays a rule leaves out
    over three years, which RRULE cannot say."""
    tokens = [t for t in _rule_parts(rule).get("X-SKIP", "").split(",") if t and not t.startswith("M")]
    if not tokens:
        return []
    kept, plain = (re.sub(r";X-SKIP=[^;]*", ";X-SKIP=" + ",".join(t for t in _rule_parts(rule)["X-SKIP"].split(",") if t not in drop), rule)
                   for drop in ((), tokens))
    plain = plain.replace(";X-SKIP=;", ";").removesuffix(";X-SKIP=")
    last = _rule_parts(rule).get("UNTIL", "99999999")
    #: Days are counted on the person's calendar, as the app counts them.
    first = loaded_users_clock(written.due).replace(tzinfo=None)
    horizon = first + timedelta(days=3 * 366)

    def days(of: str) -> set[date]:
        at, found = first, set()
        while at <= horizon and f"{at:%Y%m%d}" <= last:
            found.add(at.date())
            try:
                at = next_occurrence(of, at, day_of_month or first.day)
            except NoDayLeft:
                break
        return found

    had, has = days(plain), days(kept)
    return [
        written.line(name, *map(written.on, sorted(gone)))
        for name, gone in (("EXDATE", had - has), ("RDATE", has - had)) if gone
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


def times_of(reminder) -> tuple[Written, str, str]:
    """How a reminder's times are written, with its start and its end (a quarter of an hour when it has none). Whole
    days are written as days, whose end is the day after (RFC 5545 3.6.1), so another calendar draws them so."""
    end = reminder.end_at if reminder.kind == "event" else None
    if end:
        first, till = (loaded_users_clock(at).replace(tzinfo=None) for at in (reminder.due_at, end))
        if event_times.whole_day(first, till):
            whole = Written(reminder.due_at, days=True)
            return whole, whole.on(first.date()), whole.on(till.date() + timedelta(days=1))
    written = Written.of(reminder.due_at, reminder.recurring != "none")
    return written, written.stamp(reminder.due_at), written.stamp(end or reminder.due_at + timedelta(minutes=15))


def ics_event(session: Session, reminder, stamp: str) -> list[str]:
    written, start, end = times_of(reminder)
    lines = [
        "BEGIN:VEVENT",
        f"UID:reminder-{reminder.id}@memorymap.local",
        f"DTSTAMP:{stamp}",
        written.line("DTSTART", start),
        written.line("DTEND", end),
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
    first = loaded_users_clock(reminder.due_at).replace(tzinfo=None)
    if rule := calendar_repeat(reminder.recurring, first.date(), reminder.repeat_day, written):
        lines.append(f"RRULE:{rule}")
        lines += ics_exceptions(reminder.recurring, written, reminder.repeat_day)
        # The import takes our own repeat back as it was stored, not as a calendar had to be told it.
        lines.append(f"X-TESSELLATE-RRULE:{reminder.recurring}")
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
    stamp = utc_stamp(utcnow())
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Tessellate//Reminders//EN", "CALSCALE:GREGORIAN"]
    repeating = [r for r in reminders if times_of(r)[0].zone]
    if repeating:
        lines += zone_lines(times_of(repeating[0])[0].zone, min(r.due_at.year for r in repeating))
    for reminder in reminders:
        lines += ics_event(session, reminder, stamp)
    lines.append("END:VCALENDAR")
    body = "".join(ics_fold(line) for line in lines)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers=attachment_headers(filename),
    )
