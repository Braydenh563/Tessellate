"""Reminders and the calendar: the .ics file they leave in, and the calendar's end, refused in words, not a 500.

A due time on the calendar's last day, west of UTC, is in year 10000 once it
is UTC, and so is the next time of a repeat due in the last days. Neither can
be stored; both used to surface as an OverflowError from the database layer.
"""

from __future__ import annotations

import os
import re

from datetime import datetime, timedelta, timezone, tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Response
from sqlalchemy.orm import Session

from tessellate.ai import event_times, recognise_reminders
from tessellate.ai.repeat_exceptions import APP_ONLY
from tessellate.api.downloads import attachment_headers
from tessellate.core import clock, deps, ics_zones
from tessellate.core.config import loaded_users_clock
from tessellate.core.database import utcnow
from tessellate.entry.manager_text import readable_content
from tessellate.repo import reminders as reminder_repo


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
# in UTC with a `Z` (a repeat's on the person's own clock, with its time zone where one is known), and a UID that stays the same across exports so a second
# import updates the event instead of duplicating it.

_ICS_PRIORITY = {"high": 1, "normal": 5, "low": 9}
ICS_RRULE = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY"}


_APP_PARTS = re.compile(rf";(?:{'|'.join(APP_ONLY)})=[^;]*")
#: Rule parts `core/ics_series` cannot rebuild from another calendar's reading, so this app's file names the stored rule.
_OWN_PARTS = (*APP_ONLY, "BYMONTH", "BYSETPOS")


def repeat_zone() -> tzinfo | None:
    """The zone a repeat's days are counted in: the saved one, else this machine's. A rule's weekdays and months are
    the person's, so its times are written on that clock. None where none is known: nothing saved, and a machine that
    names no zone or runs on UTC, which says nothing about the person."""
    name = str(deps.get_config().get_preference("timezone", "") or "").strip()
    if not name:
        name = os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]
        if name.removeprefix("Etc/") == "UTC":
            return None
    if name.removeprefix("Etc/") == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(name) if name else None
    except (ZoneInfoNotFoundError, ValueError):
        return None


def _on_clock(at: datetime, zone: tzinfo | None) -> datetime:
    """A stored moment on the person's clock, naive."""
    moment = clock.aware_utc(at)
    return (moment.astimezone(zone) if zone else loaded_users_clock(moment)).replace(tzinfo=None)


def _series_zone(series, zone: tzinfo | None) -> tzinfo | None:  # noqa: ANN001
    """The clock a repeat is written on: the zone it keeps, else `zone`."""
    return ics_zones.series_zone(series.repeat_zone, zone) if series.recurring != "none" else zone


def link_zone(reminder) -> tzinfo | None:  # noqa: ANN001
    """The zone an add-event link's repeat is named in: the person's, or for a series that keeps another, that zone, or
    where it has no name the place that keeps the same time. None where none does: the link then carries no repeat."""
    if not reminder.repeat_zone or reminder.recurring == "none":
        return repeat_zone()
    zone = ics_zones.series_zone(reminder.repeat_zone, repeat_zone())
    if getattr(zone, "key", None):
        return zone
    wall = _on_clock(reminder.due_at, zone)
    name = ics_zones.named_like(reminder.repeat_zone, wall.hour, wall.minute, wall.year)
    return ZoneInfo(name) if name else None


def google_once(reminder) -> bool:  # noqa: ANN001
    """Whether Google's page gets a repeat only once, which the menu says before the press."""
    return bool(reminder.repeat_zone and reminder.recurring != "none" and link_zone(reminder) is None)


def _times(name: str, walls: list, zone: tzinfo | None, whole_day: bool = False) -> str:
    """One time property, the one way all of them are written, so a series' exceptions are the same kind of value as
    its start (RFC 5545 3.8.4.4): days; UTC moments; clock times with their TZID; or, with no zone, clock times alone
    ("floating", 3.3.5), which another calendar keeps at nine o'clock across a clock change."""
    if whole_day:
        return f"{name};VALUE=DATE:" + ",".join(f"{at:%Y%m%d}" for at in walls)
    mark = "Z" if zone is timezone.utc else ""
    head = "" if zone is None or mark else f";TZID={ics_zones.zone_key(zone)}"
    return f"{name}{head}:" + ",".join(f"{at:%Y%m%dT%H%M%S}{mark}" for at in walls)


def _as_kept(rule: str, start: datetime, day: int) -> str:
    """A rule said the way this app keeps it (RFC 5545 3.3.10 reads it otherwise): past the 28th a shorter month
    gets its last day, where a plain "the 31st" or 29 February skips it elsewhere; and a yearly rule names its own
    month, without which "the 2nd Tuesday" is the year's, "the 5th" is every month's, and a list of months is each."""
    parts = dict(part.split("=", 1) for part in rule.split(";"))
    day = int(parts.get("BYMONTHDAY", day))
    short = "BYDAY" not in parts and (day > 28 if parts["FREQ"] == "MONTHLY" else (start.month, day) == (2, 29))
    if parts["FREQ"] == "YEARLY" and (short or {"BYDAY", "BYMONTHDAY", "BYMONTH"} & set(parts)):
        parts["BYMONTH"] = str(start.month)
    elif parts["FREQ"] != "MONTHLY":
        return rule
    if short:
        parts["BYMONTHDAY"] = "-1" if day >= 31 or parts["FREQ"] == "YEARLY" else ",".join(map(str, range(28, day + 1))) + ";BYSETPOS=-1"
    return ";".join(f"{key}={value}" for key, value in parts.items())


def repeat_rule(reminder, zone: tzinfo | None, whole_day: bool = False) -> str:  # noqa: ANN001
    """A reminder's RRULE as another calendar reads it, or "" for one that does not repeat. Its last day is the kind of
    value the event's start is (RFC 5545 3.3.10): a date for a whole day, a clock time for a floating start, else that
    day's end in the person's zone, said in UTC."""
    word = ICS_RRULE.get(reminder.recurring)
    rule = f"FREQ={word}" if word else reminder.recurring
    if not rule.startswith("FREQ="):
        return ""
    start = _on_clock(reminder.due_at, zone)
    rule = _as_kept(_APP_PARTS.sub("", rule), start, reminder.repeat_day or start.day)
    if whole_day or not (last := re.search(r"UNTIL=(\d{8})(?=;|$)", rule)):
        return rule
    end = datetime.strptime(last[1], "%Y%m%d").replace(hour=23, minute=59, second=59)
    until = ics_time(end.replace(tzinfo=zone)) if zone else f"{end:%Y%m%dT%H%M%S}"
    return f"{rule[:last.start()]}UNTIL={until}{rule[last.end():]}"


#: How far ahead a zone's clock changes are written out, past the later of today and the first turn.
_ZONE_YEARS = 20


@lru_cache(maxsize=16)
def zone_lines(zone: tzinfo, first_year: int, last_year: int) -> tuple[str, ...]:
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

    lines = ["BEGIN:VTIMEZONE", f"TZID:{ics_zones.zone_key(zone)}"]
    for (kind, before, now, name), times in found.items():
        lines += [f"BEGIN:{kind}", f"DTSTART:{times[0]}", *([f"RDATE:{','.join(times[1:])}"] if times[1:] else []),
                  f"TZOFFSETFROM:{said(before)}", f"TZOFFSETTO:{said(now)}", *([f"TZNAME:{name}"] if name else []), f"END:{kind}"]
    return (*lines, "END:VTIMEZONE")


#: How far ahead the holidays a repeat passes over are written into the file, for a repeat with no last day.
_HOLIDAY_YEARS = 3


def holiday_days(reminder, first: datetime) -> tuple[set, set]:  # noqa: ANN001
    """The coming days a public holiday (or a date the rule leaves out) takes from the plain rule, and the working
    days that stand in: RRULE has no word for either. `first` is the start on the person's clock."""
    rule = reminder.recurring
    if not _APP_PARTS.search(rule):
        return set(), set()
    last = first.replace(year=first.year + _HOLIDAY_YEARS, day=min(first.day, 28))

    def turns(said: str) -> set:
        days, at = set(), first
        while True:
            at = recognise_reminders.next_occurrence(said, at, reminder.repeat_day or first.day)
            if at > last or recognise_reminders.past_end(said, at.date()):
                return days
            days.add(at.date())

    kept, raw = turns(rule), turns(_APP_PARTS.sub("", rule))
    return raw - kept, kept - raw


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


def ics_span(reminder, zone: tzinfo | None) -> list[str]:
    """When it is. Whole days are written as days, whose end is the day after (RFC 5545 3.6.1), so another calendar
    draws them so. A one-off is a moment; a repeat is a time on the person's clock, in their zone."""
    end = reminder.end_at if reminder.kind == "event" else None
    if end:
        first, till = (loaded_users_clock(at).replace(tzinfo=None) for at in (reminder.due_at, end))
        if event_times.whole_day(first, till):
            return [_times("DTSTART", [first], None, True), _times("DTEND", [till + timedelta(days=1)], None, True)]
    if reminder.recurring == "none":
        zone = timezone.utc
    till = end or reminder.due_at + timedelta(minutes=15)
    return [_times(name, [_on_clock(at, zone)], zone) for name, at in (("DTSTART", reminder.due_at), ("DTEND", till))]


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
        first = _on_clock(series.due_at, _series_zone(series, None)).date()
        for day, moved in sorted(event_times.skipped(series.skip_dates).items()):
            if day <= first:
                continue
            here = by_time.get((series.text, moved))
            if here is not None and here.id not in stands_for:
                stands_for[here.id] = (series, day)
            else:
                excluded.setdefault(series.id, []).append(day)
    return excluded, stands_for


def _series_times(name: str, series, zone: tzinfo | None, days) -> str:  # noqa: ANN001
    """`EXDATE`, `RDATE` or `RECURRENCE-ID` for these days of a series, each at the series' time, written as its
    DTSTART is."""
    whole = ";VALUE=DATE:" in ics_span(series, zone)[0]
    at = _on_clock(series.due_at, zone).time()
    return _times(name, [datetime.combine(day, at) for day in sorted(days)], zone, whole)


def _repeat_lines(reminder, zone: tzinfo | None, whole_day: bool, excluded: list) -> list[str]:  # noqa: ANN001
    """The rule and what it takes out and puts in: the days left out here and the holidays' in one `EXDATE`, so no day
    is said twice."""
    rule = repeat_rule(reminder, zone, whole_day)
    if not rule:
        return []
    lines = [f"RRULE:{rule}"]
    #: Past the 28th "monthly" and the rule for that day are written alike; this says which to read back. A rule
    #: another calendar has no words for is named too, beside the RRULE written for it: an import takes it back only
    #: while the RRULE is still that one.
    if reminder.recurring == "monthly":
        lines.append("X-TESSELLATE-REPEAT:monthly")
    elif any(f";{part}=" in reminder.recurring for part in _OWN_PARTS):
        lines += [f"X-TESSELLATE-REPEAT:{reminder.recurring}", f"X-TESSELLATE-RRULE:{rule}"]
    out, extra = holiday_days(reminder, _on_clock(reminder.due_at, zone))
    for name, days in (("EXDATE", out | set(excluded)), ("RDATE", extra - set(excluded))):
        if days:
            lines.append(_series_times(name, reminder, zone, days))
    return lines


def ics_event(session: Session, reminder, stamp: str, zone: tzinfo | None, excluded: list, stands_for: tuple | None,
              *, notes: bool = True) -> list[str]:
    #: A moved time's RECURRENCE-ID is written as its series' own start is.
    theirs = _series_zone(stands_for[0], zone) if stands_for else zone
    zone = _series_zone(reminder, zone)
    span = ics_span(reminder, zone)
    lines = [
        "BEGIN:VEVENT",
        f"UID:{_uid(stands_for[0] if stands_for else reminder)}",
        #: A moved time of a series is the series' UID; this says which reminder it is here.
        *([_series_times("RECURRENCE-ID", stands_for[0], theirs, [stands_for[1]]), f"X-TESSELLATE-ID:{_uid(reminder)}"] if stands_for else []),
        f"DTSTAMP:{stamp}",
        *span,
        f"SUMMARY:{ics_text(reminder.text)}",
        # The import tells an event's real end from a reminder's 15 minute stand-in by this (L-timeline-1720).
        f"X-TESSELLATE-KIND:{(reminder.kind or 'reminder').upper()}",
        f"PRIORITY:{_ICS_PRIORITY.get(reminder.priority, 5)}",
    ]
    opening = " ".join(filter(None, (reminder.description, _event_details(session, reminder) if notes else "")))
    if opening:
        lines.append(f"DESCRIPTION:{ics_text(opening)}")
    if reminder.location:
        lines.append(f"LOCATION:{ics_text(reminder.location)}")
    lines += _repeat_lines(reminder, zone, ";VALUE=DATE:" in span[0], excluded)
    if reminder.repeat_zone and reminder.recurring != "none":
        lines.append(f"X-TESSELLATE-ZONE:{reminder.repeat_zone}")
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


def ics_response(session: Session, reminders: list, filename: str, *, notes: bool = True) -> Response:
    stamp = ics_time(utcnow())
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Tessellate//Reminders//EN", "CALSCALE:GREGORIAN"]
    excluded, stands_for = _left_out(reminders)
    zone = repeat_zone()
    events: list[str] = []
    for reminder in reminders:
        events += ics_event(session, reminder, stamp, zone, excluded.get(reminder.id, []), stands_for.get(reminder.id),
                            notes=notes)
    #: A VTIMEZONE for every TZID the events point at, from its first year on.
    named: dict[str, list[int]] = {}
    for line in events:
        if line.startswith("DTSTART;TZID="):
            head, _, at = line.removeprefix("DTSTART;TZID=").rpartition(":")
            named.setdefault(head, []).append(int(at[:4]))
    for name, starts in named.items():
        lines += zone_lines(ics_zones.zone_named(name), min(starts) - 1, max(*starts, utcnow().year) + _ZONE_YEARS)
    lines += events
    lines.append("END:VCALENDAR")
    body = "".join(ics_fold(line) for line in lines)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers=attachment_headers(filename),
    )
