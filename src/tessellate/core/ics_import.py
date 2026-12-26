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
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from tessellate.ai import recognise_reminders, recognise_rules
from tessellate.core import ring_times

#: A bigger file is not a reminders export; the cap keeps a stray upload of a
#: whole calendar archive from being read into memory line by line.
MAX_BYTES = 2_000_000
#: The same cap the create route puts on a reminder's text.
MAX_TEXT = 500
MAX_ALERT_MINUTES = 43200
#: The most repeats a COUNT is walked over to find its last day.
MAX_COUNT = 5000


@dataclass
class IcsReminder:
    """One event, read as the fields a reminder has."""

    line: int
    text: str = ""
    due_at: datetime | None = None
    priority: str = "normal"
    recurring: str = "none"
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
    #: The file's RRULE as written, the day its start fell on where it was written, and whether the
    #: rule is one a reminder cannot repeat by (it comes in once, and the report says so).
    rule: str = ""
    start_day: date | None = None
    once: bool = False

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
    zone_name = params.get("TZID")
    zone = local
    if zone_name:
        try:
            zone = ZoneInfo(zone_name)
        except (ZoneInfoNotFoundError, ValueError):
            zone = local
    return _to_utc(moment, zone)


def _to_utc(moment: datetime, zone) -> datetime:
    return moment.replace(tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)


def _last_day(value: str, local) -> str:  # noqa: ANN001
    """An UNTIL as the last day in the person's own days: a Z time is moved to their clock first."""
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone(local).strftime("%Y%m%d")
    return value[:8]


def _plain_days(parts: dict[str, str], shift: int) -> None:
    """BYDAY as the store's weekly step reads it, moved by the days the person's zone moves the start."""
    codes = recognise_rules._WEEKDAY_CODES
    #: "Every weekday" written as a daily rule: a daily step does not look at BYDAY, a weekly one does.
    if parts.get("FREQ") == "DAILY" and "BYDAY" in parts and "INTERVAL" not in parts:
        parts["FREQ"] = "WEEKLY"
    days = parts.get("BYDAY", "").split(",")
    if shift and all(day in codes for day in days):
        parts["BYDAY"] = ",".join(codes[(codes.index(day) + shift) % 7] for day in days)


def _month_end(parts: dict[str, str]) -> None:
    """"The last day", or the last of 28 to 30, as the day the store keeps: it clamps to a shorter month itself."""
    days = parts.get("BYMONTHDAY", "")
    if days == "-1":
        parts["BYMONTHDAY"] = "31"
    elif parts.get("BYSETPOS") == "-1" and days in ("28,29", "28,29,30", "28,29,30,31"):
        parts["BYMONTHDAY"] = days.rsplit(",", 1)[1]
        del parts["BYSETPOS"]


def _plain_parts(rule: str, start: datetime, shift: int) -> dict[str, str]:
    """A rule's parts with another calendar's spellings written the store's way."""
    parts = dict(part.split("=", 1) for part in rule.split(";") if "=" in part)
    parts.pop("WKST", None)
    if parts.get("INTERVAL") == "1":
        del parts["INTERVAL"]
    if parts.get("FREQ") == "YEARLY" and parts.get("BYMONTH") == str((start - timedelta(days=shift)).month):
        del parts["BYMONTH"]
    if "BYSETPOS" in parts and parts.get("BYDAY") in recognise_rules._WEEKDAY_CODES and parts["BYSETPOS"] in ("-1", "1", "2", "3", "4"):
        parts["BYDAY"] = parts.pop("BYSETPOS") + parts["BYDAY"]
    _plain_days(parts, shift)
    _month_end(parts)
    return parts


def _kept_rule(rule: str, start: datetime, shift: int, local) -> str | None:  # noqa: ANN001
    """Another calendar's RRULE as a `recurring` the store keeps, or None when it cannot say it.

    Google and Outlook write parts that change nothing here (WKST, INTERVAL=1, a yearly BYMONTH that is the start's
    own month), a BYSETPOS for "the second Tuesday", an UNTIL with a time, and a COUNT; each made the whole rule
    unreadable, so the series came in once or not at all. `start` is the first time on the person's clock and `shift`
    how many days their zone moved it from the day the file names."""
    parts = _plain_parts(rule, start, shift)
    until = parts.pop("UNTIL", None)
    count = parts.pop("COUNT", None)
    if set(parts) - {"FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "BYHOUR", "BYMINUTE", "BYSECOND"}:
        return None
    kept = ";".join(f"{key}={parts[key]}" for key in ("FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY") if key in parts)
    if count:
        at = start
        for _ in range(min(int(count), MAX_COUNT) - 1):
            at = recognise_rules.next_occurrence(kept, at, start.day)
        until = at.strftime("%Y%m%d")
    elif until:
        until = _last_day(until, local)
    return recognise_reminders.stored_repeat(f"{kept};UNTIL={until}" if until else kept)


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
    if name in ("DUE", "DTSTART") and value.strip()[:8].isdigit():
        event.start_day = datetime.strptime(value.strip()[:8], "%Y%m%d").date()
    if name == "DUE":
        event.due_at, event.due_said = _when(value, params, local), True
    elif name == "DTSTART" and not event.due_said:
        event.due_at = _when(value, params, local)
        if _is_day(value, params):
            event.whole_from = _day(value, local)
    elif name == "DTEND":
        # A date-only end is exclusive (RFC 5545 3.6.1): the event runs to the last minute of the day before.
        event.end_at = _day(value, local) - timedelta(minutes=1) if _is_day(value, params) else _when(value, params, local)
    elif name == "X-TESSELLATE-KIND":
        event.kind = value.strip().lower()
    elif name == "RRULE":
        event.rule = value.strip().upper()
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
    elif name == "DESCRIPTION":
        event.description = _unescape(value).strip()
    elif name == "LOCATION":
        event.location = " ".join(_unescape(value).split())
    elif name == "ATTENDEE":
        #: The name the calendar shows (`CN`), else the address before its "@".
        who = params.get("CN") or value.strip().removeprefix("mailto:").removeprefix("MAILTO:").split("@")[0]
        event.people.append(who.strip('" '))
    elif name == "UID":
        event.own_id = _own_id(value.strip())


#: The parts of a calendar file that become a reminder, and what each is called.
_WHAT = {"VEVENT": "event", "VTODO": "to-do"}


def read(text: str, tz_offset_minutes: int = 0, zone=None) -> IcsReading:  # noqa: ANN001
    """Every VEVENT and VTODO in `text`, each a reminder or a line in `skipped`."""
    #: `zone` knows when the person's clocks change; the offset alone is only today's.
    local = zone or timezone(timedelta(minutes=tz_offset_minutes))
    reading = IcsReading()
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
            _close(event, reading, local)
            event = None
        elif event is not None and not event.problem:
            try:
                _apply(event, name, params, value, local, in_alarm)
            except ValueError:
                event.problem = f"line {number}: {name} {value.strip()[:40]!r} is not a date this can read"
    return reading


def _close(event: IcsReminder, reading: IcsReading, local) -> None:  # noqa: ANN001
    problem = event.problem
    if not problem and not event.text:
        problem = f"line {event.line}: the {event.what} has no summary"
    if not problem and event.due_at is None:
        problem = f"line {event.line}: the {event.what} has no {'start' if event.what == 'event' else 'due date'}"
    if problem:
        reading.skipped.append({"line": event.line, "text": event.text, "reason": problem})
    else:
        if event.rule:
            start = event.due_at.replace(tzinfo=timezone.utc).astimezone(local).replace(tzinfo=None)
            shift = (start.date() - event.start_day).days if event.start_day else 0
            try:
                kept = _kept_rule(event.rule, start, shift, local)
            except (ValueError, KeyError, StopIteration, OverflowError):
                kept = None
            event.recurring, event.once = kept or "none", kept is None
        if event.whole_from and event.end_at:
            if event.kind == "event" or event.end_at - event.whole_from > timedelta(days=1):
                event.due_at = event.whole_from
            else:
                event.end_at = None
        reading.events.append(event)
