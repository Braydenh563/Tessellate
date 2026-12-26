"""Reading an `.ics` file as reminders (TIMELINE_PLAN section 9, decision 17).

The other half of `routes_reminders`' export: a calendar file from a phone or
another app becomes reminders, with a report of what was skipped and why, so
one bad event never costs the rest of the file. Only what a reminder can hold
is read: the summary, the start, a repeat the store can say, the priority,
the first alarm, a completed status, the place, the people and an end time
(L-timeline-1720: a real end makes the reminder an event; this app's own
export names its kind, and an older one's 15 minute stand-in is no end).

Times: a `Z` time is UTC; a `TZID=` time is that zone where this machine
knows it; a floating time or a date with no time is the reader's own clock
(`tz_offset_minutes`), a date alone at 09:00, the hour the reminders' quick
set uses for "tomorrow". Stored naive UTC, the way every reminder is.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import MAXYEAR, MINYEAR, date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from tessellate.core import ics_repeat, ring_times

#: A bigger file is not a reminders export; the cap keeps a stray upload of a
#: whole calendar archive from being read into memory line by line.
MAX_BYTES = 2_000_000
#: The same cap the create route puts on a reminder's text.
MAX_TEXT = 500
MAX_ALERT_MINUTES = 43200


@dataclass
class IcsReminder:
    """One event, read as the fields a reminder has."""

    line: int
    text: str = ""
    due_at: datetime | None = None
    priority: str = "normal"
    recurring: str = "none"
    #: The month day a repeat was begun on, when a shorter month has none (`Reminder.repeat_day`).
    repeat_day: int | None = None
    #: The calendar's own RRULE and the zone its start is in, read together at the event's end: either may come first.
    rule: str = ""
    zone: tzinfo = timezone.utc
    #: It repeats in a way the store cannot say, so only this one time comes in: told, not dropped.
    once: bool = False
    #: Times the series does not ring: EXDATE, and the old times of occurrences moved or cancelled on their own.
    #: A `datetime` is a moment (naive UTC), a `date` a day where the event is.
    excluded: set = field(default_factory=set)
    #: Some of those cannot be stored (later than the next time, or unreadable), so the reminder will ring on them.
    excepted: bool = False
    uid: str = ""
    #: The time an occurrence changed on its own stood at (RECURRENCE-ID), and whether every later one changed too.
    replaces: datetime | date | None = None
    onwards: bool = False
    cancelled: bool = False
    alert_minutes: int | None = None
    done: bool = False
    #: `reminder-<id>@memorymap.local`: an event this app exported, which an
    #: import updates rather than duplicates.
    own_id: int | None = None
    problem: str = ""
    #: What the calendar says about the event (L-general-1566): DESCRIPTION, LOCATION and ATTENDEE.
    description: str = ""
    location: str = ""
    people: list[str] = field(default_factory=list)
    #: DTEND as naive UTC; `kind` is this app's own export naming the row ("event" or "reminder").
    end_at: datetime | None = None
    #: Midnight of the first day when the file gave days, not times: an event of whole days starts there; a lone day is a reminder at the usual time.
    whole_from: datetime | None = None
    kind: str = ""
    #: "event", or "to-do" (VTODO, how Apple Reminders and task apps write one): its DUE is the time, not its start.
    what: str = "event"
    due_said: bool = False

    @property
    def event_end(self) -> datetime | None:
        """The end that makes this an event, or None: a file's end after the start, unless the kind says
        reminder, or the file is this app's older export (its own UID) and the end is the 15 minute stand-in."""
        end = self.end_at
        if end is None or self.due_at is None or end <= self.due_at or self.kind == "reminder":
            return None
        if not self.kind and self.own_id is not None and end - self.due_at == timedelta(minutes=15):
            return None
        return end


@dataclass
class IcsReading:
    events: list[IcsReminder] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    #: The moment a repeating series is brought up to, or None to leave each at its first time.
    now: datetime | None = None
    #: The reader's zone, whose days a repeat is completed in.
    reader: tzinfo = timezone.utc


def _unfold(text: str) -> list[tuple[int, str]]:
    """Logical lines with their first physical line number (RFC 5545 3.1)."""
    out: list[tuple[int, str]] = []
    for number, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), start=1):
        if raw[:1] in (" ", "\t") and out:
            out[-1] = (out[-1][0], out[-1][1] + raw[1:])
        elif raw.strip():
            out.append((number, raw))
    return out


def _split(line: str) -> tuple[str, dict[str, str], str]:
    """`NAME;PARAM=V:value` as the name, its params and the value."""
    head, _, value = line.partition(":")
    name, *params = head.split(";")
    found = {}
    for param in params:
        key, _, val = param.partition("=")
        found[key.upper()] = val.strip('"')
    return name.upper(), found, value


def _unescape(value: str) -> str:
    out, i = [], 0
    while i < len(value):
        char = value[i]
        if char == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append("\n" if nxt in "nN" else nxt)
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def _is_day(value: str, params: dict[str, str]) -> bool:
    return params.get("VALUE") == "DATE" or len(value.strip()) == 8


def _day(value: str, local: timezone) -> datetime:
    """A date's midnight, as naive UTC."""
    return _to_utc(datetime.strptime(value.strip(), "%Y%m%d"), local)


def _when(value: str, params: dict[str, str], local: timezone) -> datetime:
    """A DTSTART as naive UTC; ValueError for a value that is not one."""
    if _is_day(value, params):
        return _to_utc(datetime.combine(datetime.strptime(value.strip(), "%Y%m%d"), ring_times.default_time()), local)  # a day names no time
    value = value.strip()
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ")
    moment = datetime.strptime(value, "%Y%m%dT%H%M%S")
    return _to_utc(moment, _zone(params, local))


def _zone(params: dict[str, str], local: tzinfo) -> tzinfo:
    """The zone a property names, where this machine knows it, else the reader's own."""
    if not params.get("TZID"):
        return local
    try:
        return ZoneInfo(params["TZID"])
    except (ZoneInfoNotFoundError, ValueError):
        return local


def _zone_of(value: str, params: dict[str, str], local: tzinfo) -> tzinfo:
    """The zone a time is kept in: a `Z` time repeats on UTC's days, not the reader's."""
    return timezone.utc if value.strip().endswith("Z") else _zone(params, local)


def _moment(value: str, params: dict[str, str], local: timezone) -> datetime | date:
    """An occurrence named by EXDATE or RECURRENCE-ID: a day, or a moment as naive UTC."""
    if _is_day(value, params):
        return datetime.strptime(value.strip(), "%Y%m%d").date()
    return _when(value, params, local)


def _exclude(event: IcsReminder, params: dict[str, str], value: str, local: timezone) -> None:
    """EXDATE's times; one that cannot be read is said, and never costs the event."""
    for item in value.split(","):
        try:
            if len(event.excluded) >= ics_repeat._MOST:
                raise ValueError
            event.excluded.add(_moment(item, params, local))
        except (ValueError, OverflowError):
            event.excepted = True


def _to_utc(moment: datetime, zone) -> datetime:
    return moment.replace(tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)


def _priority(value: str) -> str:
    """RFC 5545's 1 to 9, read back the way the export writes it (1, 5, 9)."""
    try:
        number = int(value)
    except ValueError:
        return "normal"
    if 1 <= number <= 4:
        return "high"
    if number >= 6:
        return "low"
    return "normal"


def _alert(value: str) -> int | None:
    """`-PT15M`, `-PT2H`, `-P1D` (or `-P1DT2H`) as minutes before; None for
    an alarm at the time itself or after it, which a reminder already is."""
    value = value.strip().upper()
    if not value.startswith("-P"):
        return None
    days, _, clock = value[2:].partition("T")
    minutes = 0
    if days:
        weeks = days.endswith("W")
        count = int(days[:-1])
        minutes += count * (7 * 1440 if weeks else 1440)
    number = ""
    for char in clock:
        if char.isdigit():
            number += char
            continue
        minutes += int(number or 0) * {"H": 60, "M": 1, "S": 0}.get(char, 0)
        number = ""
    return min(minutes, MAX_ALERT_MINUTES) or None


def _own_id(uid: str) -> int | None:
    head, _, host = uid.partition("@")
    if host != "memorymap.local" or not head.startswith("reminder-"):
        return None
    tail = head.removeprefix("reminder-")
    return int(tail) if tail.isdigit() else None


def _apply_when(event: IcsReminder, name: str, params: dict[str, str], value: str, local: timezone) -> bool:
    """The event's time, its end, its repeat and its kind; False for any other property."""
    if name == "DUE":
        event.due_at, event.due_said, event.zone = _when(value, params, local), True, _zone_of(value, params, local)
    elif name == "DTSTART" and not event.due_said:
        event.due_at, event.zone = _when(value, params, local), _zone_of(value, params, local)
        if _is_day(value, params):
            event.whole_from = _day(value, local)
    elif name == "DTEND":
        # A date-only end is exclusive (RFC 5545 3.6.1): the event runs to the last minute of the day before.
        event.end_at = _day(value, local) - timedelta(minutes=1) if _is_day(value, params) else _when(value, params, local)
    elif name == "X-TESSELLATE-KIND":
        event.kind = value.strip().lower()
    elif name == "RRULE":
        event.rule = value.strip()
    elif name == "EXDATE":
        _exclude(event, params, value, local)
    elif name == "RECURRENCE-ID":
        event.replaces, event.onwards = _moment(value, params, local), "RANGE" in params
    else:
        return False
    return True


def _apply(event: IcsReminder, name: str, params: dict[str, str], value: str, local: timezone, in_alarm: bool) -> None:
    """One property of an event onto the reminder it is becoming."""
    if in_alarm:
        if name == "TRIGGER" and event.alert_minutes is None:
            event.alert_minutes = _alert(value)
        return
    if _apply_when(event, name, params, value, local):
        return
    if name == "SUMMARY":
        event.text = " ".join(_unescape(value).split())[:MAX_TEXT]
    elif name == "PRIORITY":
        event.priority = _priority(value)
    elif name == "STATUS":
        event.done = value.strip().upper() == "COMPLETED"
        event.cancelled = value.strip().upper() == "CANCELLED"
    elif name == "DESCRIPTION":
        event.description = _unescape(value).strip()
    elif name == "LOCATION":
        event.location = " ".join(_unescape(value).split())
    elif name == "ATTENDEE":
        #: The name the calendar shows (`CN`), else the address before its "@".
        who = params.get("CN") or value.strip().removeprefix("mailto:").removeprefix("MAILTO:").split("@")[0]
        event.people.append(who.strip('" '))
    elif name == "UID":
        event.uid, event.own_id = value.strip(), _own_id(value.strip())


#: The parts of a calendar file that become a reminder, and what each is called.
_WHAT = {"VEVENT": "event", "VTODO": "to-do"}


def read(text: str, tz_offset_minutes: int = 0, now: datetime | None = None, reader: tzinfo | None = None) -> IcsReading:
    """Every VEVENT and VTODO in `text`, each a reminder or a line in `skipped`. With `now`, a series already
    running comes in at its next time. `reader` is the zone repeats are completed in, when more than the offset."""
    local = timezone(timedelta(minutes=tz_offset_minutes))
    reading = IcsReading(now=now, reader=reader or local)
    found = _blocks(text, local)
    #: An occurrence changed on its own may come before or after its series, so all are read before any is closed.
    _replaced(found)
    for event in found:
        _close(event, reading)
    return reading


def _blocks(text: str, local: timezone) -> list[IcsReminder]:
    """The file's events and to-dos as read, none of them yet judged."""
    found: list[IcsReminder] = []
    event: IcsReminder | None = None
    in_alarm = False
    for number, line in _unfold(text):
        name, params, value = _split(line)
        if name == "BEGIN" and value.upper() in _WHAT:
            event, in_alarm = IcsReminder(line=number, what=_WHAT[value.upper()]), False
        elif name == "BEGIN" and value.upper() == "VALARM":
            in_alarm = True
        elif name == "END" and value.upper() == "VALARM":
            in_alarm = False
        elif name == "END" and value.upper() in _WHAT and event is not None:
            found.append(event)
            event = None
        elif event is not None and not event.problem:
            try:
                _apply(event, name, params, value, local, in_alarm)
            except (ValueError, OverflowError):
                event.problem = f"line {number}: {name} {value.strip()[:40]!r} is not a date this can read"
    return found


def _replaced(found: list[IcsReminder]) -> None:
    """Each series told the times its own changed occurrences stood at (same UID, RECURRENCE-ID)."""
    series: dict[str, list[IcsReminder]] = {}
    for event in found:
        if event.uid and event.rule and event.replaces is None:
            series.setdefault(event.uid, []).append(event)
    for event in found:
        if event.replaces is None:
            continue
        #: Never the series' own row, even when this app named it: one moved date must not overwrite the repeat.
        event.own_id, event.rule = None, ""
        for master in series.get(event.uid, []):
            master.excluded.add(event.replaces)
            master.excepted = master.excepted or event.onwards


def _problem(event: IcsReminder) -> str:
    if event.problem:
        return event.problem
    if event.replaces is not None and event.cancelled:
        return f"line {event.line}: cancelled in the calendar"
    if not event.text:
        return f"line {event.line}: the {event.what} has no summary"
    if event.due_at is None:
        return f"line {event.line}: the {event.what} has no {'start' if event.what == 'event' else 'due date'}"
    return ""


def _close(event: IcsReminder, reading: IcsReading) -> None:
    problem = _problem(event)
    if not problem:
        try:
            problem = _timed(event, reading)
        except (ValueError, OverflowError):  # a time at the very edge of the calendar, moved past it
            problem = f"line {event.line}: the {event.what} is at a time this cannot reckon"
    if problem:
        reading.skipped.append({"line": event.line, "text": event.text, "reason": problem})
    else:
        reading.events.append(event)


def _timed(event: IcsReminder, reading: IcsReading) -> str:
    """The event's days and repeat settled; why it is left out, or ""."""
    if event.whole_from and event.end_at:
        if event.kind == "event" or event.end_at - event.whole_from > timedelta(days=1):
            event.due_at = event.whole_from
        else:
            event.end_at = None
    if event.rule and not _repeat(event, reading):
        return f"line {event.line}: cancelled in the calendar"
    #: No zone's clock can show the first or last year's edges.
    if not MINYEAR < event.due_at.year < MAXYEAR:
        return f"line {event.line}: the {event.what} is at a time this cannot reckon"
    return ""


def _is_cancelled(event: IcsReminder, at: datetime) -> bool:
    return at.astimezone(timezone.utc).replace(tzinfo=None) in event.excluded or at.date() in event.excluded


def _rings_on_a_cancelled_date(event: IcsReminder, rule: str, at: datetime) -> bool:
    """Whether the series, kept from `at`, still has a cancelled time ahead of it that no reminder can hold."""
    after = at.astimezone(timezone.utc).replace(tzinfo=None)
    for gone in event.excluded:
        later = gone > after if isinstance(gone, datetime) else gone > at.date()
        if later and not ics_repeat.recognise_rules.past_end(rule, gone.date() if isinstance(gone, datetime) else gone):
            return True
    return False


def _move(event: IcsReminder, at: datetime) -> None:
    moved = at.astimezone(timezone.utc).replace(tzinfo=None) - event.due_at
    event.due_at += moved
    event.end_at = event.end_at + moved if event.end_at else None


def _month_day(event: IcsReminder, begun: int, at: datetime) -> int | None:
    """The 31st a series was begun on, when its next time is in a month without one: it goes back to it after."""
    monthly = event.recurring.lower().startswith(("monthly", "freq=monthly", "yearly", "freq=yearly"))
    return begun if monthly and begun > at.day >= 28 and "BYDAY" not in event.recurring else None


def _repeat(event: IcsReminder, reading: IcsReading) -> bool:
    """The event's repeat, and the series brought to its next time; one the store cannot say is told, not dropped.
    False when every time it has is cancelled."""
    start = event.due_at.replace(tzinfo=timezone.utc).astimezone(event.zone)
    try:
        rule = ics_repeat.stored(event.rule, start, own=event.own_id is not None)
    except (ValueError, OverflowError):  # an INTERVAL, UNTIL or COUNT that is not one
        rule = None
    if rule is None:
        event.once = True
        return not _is_cancelled(event, start)
    event.recurring = rule
    #: This app's own export is the row as it stands, overdue or not.
    if event.done or event.own_id is not None:
        return True
    at = start
    if reading.now is not None:
        ahead = start if rule == "none" else ics_repeat.next_time(rule, start, reading.now)
        if ahead is not None:
            ahead = ics_repeat.past_cancelled(rule, ahead, start.day, lambda t: _is_cancelled(event, t), len(event.excluded))
        if ahead is None:
            event.recurring = "none"  # the series has ended: judged as the single past event it now is
            return not _is_cancelled(event, start)
        at = ahead
    theirs = ics_repeat.in_their_days(rule, start.day, at.date(), at.astimezone(reading.reader).date())
    #: A repeat whose days cannot be said in the reader's comes in as its next time alone, never on the wrong days.
    event.once = theirs is None
    event.recurring = theirs or "none"
    event.excepted = event.recurring != "none" and (event.excepted or _rings_on_a_cancelled_date(event, rule, at))
    event.repeat_day = _month_day(event, start.day, at)
    _move(event, at)
    return True
