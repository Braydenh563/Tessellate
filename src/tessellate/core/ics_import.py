"""Reading an `.ics` file as reminders (TIMELINE_PLAN section 9, decision 17).

The other half of `routes_reminders`' export: a calendar file from a phone or
another app becomes reminders, with a report of what was skipped and why, so
one bad event never costs the rest of the file. Only what a reminder can hold
is read: the summary, the start, a repeat the store can say, the priority,
the first alarm, a completed status, the place, the people and an end time
(L-timeline-1720: a real end makes the reminder an event; this app's own
export names its kind, and an older one's 15 minute stand-in is no end).

Times: a `Z` time is UTC; a `TZID=` time is that zone, by its IANA or Outlook
name (`ics_zones`), and an event in a zone this cannot place is said and left
out; a floating time or a date with no time is the reader's own clock
(`tz_offset_minutes`), a date alone at 09:00, the hour the reminders' quick
set uses for "tomorrow". Stored naive UTC, the way every reminder is.

A repeat comes in at its next real time, walked in the zone it was written in
(`ics_series`), with its excluded, moved and cancelled times honoured; where the
person's clock cannot hold it the reminder keeps that zone (`repeat_zone`); one
no reminder can hold exactly comes in once and the report names it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from tessellate.ai import event_times, recognise_reminders, repeat_exceptions
from tessellate.core import ics_series, ics_zones, ring_times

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
    #: The file's RRULE as written, the day of the month a kept repeat means when that is past the 28th, and whether
    #: the series is one a reminder cannot hold (it comes in once, and the report says so).
    rule: str = ""
    repeat_day: int | None = None
    once: bool = False
    #: The zone a kept repeat is stepped in (`Reminder.repeat_zone`), and the one this app's own export names.
    repeat_zone: str | None = None
    own_zone: str = ""
    #: A kept repeat's left-out days (`event_times.skipped`), and which reminder a moved time of one is (our export says).
    skips: str | None = None
    override_id: int | None = None
    #: This app's own export names the stored repeat when an RRULE cannot say it, and the RRULE it wrote beside it.
    own_rule: str = ""
    own_written: str = ""
    was_monthly: bool = False
    #: The zones the file describes itself, by TZID (one dict for the whole file).
    zones: dict = field(default_factory=dict)
    #: The time the rule counts from, on the clock it was written by: (wall time, zone, a date alone).
    anchor: tuple | None = None
    uid: str = ""
    #: EXDATE and RDATE as anchors, and the RECURRENCE-ID of an event that stands for one time of a series.
    excluded: list = field(default_factory=list)
    added: list = field(default_factory=list)
    instead_of: tuple | None = None
    from_here_on: bool = False
    cancelled: bool = False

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
    out: list[tuple[int, list[str]]] = []
    for number, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), start=1):
        if raw[:1] in (" ", "\t") and out:
            out[-1][1].append(raw[1:])
        elif raw.strip():
            out.append((number, [raw]))
    #: Joined once: a value folded over many lines, added to line by line, was copied over and over.
    return [(number, "".join(parts)) for number, parts in out]


#: A name or a parameter, then the ":" that starts the value: a quoted parameter may hold ":" and ";" (RFC 5545 3.2).
_PIECE = re.compile(r'((?:"[^"]*"|[^";:])*)([;:]|$)')


_DATED = ("DTSTART", "DTEND", "DUE", "EXDATE", "RDATE", "RECURRENCE-ID")


def _split(line: str) -> tuple[str, dict[str, str], str]:
    """`NAME;PARAM=V:value` as the name, its params and the value."""
    head: list[str] = []
    at = 0
    while True:
        piece = _PIECE.match(line, at)
        if piece is None:  # a quote that never closes: the rest is the head
            head.append(line[at:])
            at = len(line)
            break
        head.append(piece[1])
        at = piece.end()
        if piece[2] != ";":
            break
    name, *params = head
    found = {}
    for param in params:
        key, _, val = param.partition("=")
        found[key.upper()] = val.strip('"')
    value = line[at:]
    #: A date holds no ":", so one left in its value is the zone's, written unquoted ("GMT+01:00", "tzone://...").
    if name.upper() in _DATED and "TZID" in found and ":" in value:
        rest, _, value = value.rpartition(":")
        found["TZID"] += f":{rest}"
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


class _UnknownZone(ValueError):
    pass


def _anchor(value: str, params: dict[str, str], local, zones: dict) -> tuple:  # noqa: ANN001
    """A date or time as (wall time, its zone, whether it is a date alone); ValueError for a value that is neither."""
    if _is_day(value, params):  # a day names no time
        return datetime.combine(datetime.strptime(value.strip()[:8], "%Y%m%d"), ring_times.default_time()), local, True
    value = value.strip()
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ"), timezone.utc, False
    zone_name = params.get("TZID")
    zone = ics_zones.zone_named(zone_name) or zones.get(zone_name) if zone_name else local
    if zone is None:
        raise _UnknownZone(zone_name)
    return datetime.strptime(value, "%Y%m%dT%H%M%S"), zone, False


def _when(value: str, params: dict[str, str], local: timezone, zones: dict) -> datetime:
    """A DTSTART as naive UTC."""
    wall, zone, _ = _anchor(value, params, local, zones)
    return ics_series.utc(wall, zone)


def _day(value: str, local: timezone) -> datetime:
    """A date's midnight, as naive UTC."""
    return ics_series.utc(datetime.strptime(value.strip(), "%Y%m%d"), local)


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
    if name == "DUE" or (name == "DTSTART" and not event.due_said):
        event.anchor = _anchor(value, params, local, event.zones)
        event.due_at, event.due_said = ics_series.utc(*event.anchor[:2]), name == "DUE"
        if name == "DTSTART" and event.anchor[2]:
            event.whole_from = _day(value, local)
    elif name == "DTEND":
        # A date-only end is exclusive (RFC 5545 3.6.1): the event runs to the last minute of the day before.
        event.end_at = _day(value, local) - timedelta(minutes=1) if _is_day(value, params) else _when(value, params, local, event.zones)
    elif name in ("EXDATE", "RDATE"):
        times = [_anchor(one.split("/")[0], params, local, event.zones) for one in value.split(",") if one.strip()]
        (event.excluded if name == "EXDATE" else event.added).extend(times)
    elif name == "RECURRENCE-ID":
        event.instead_of = _anchor(value, params, local, event.zones)
        event.from_here_on = params.get("RANGE", "").upper() == "THISANDFUTURE"
    elif name == "RRULE":
        event.rule = value.strip().upper()
    else:
        return _apply_ours(event, name, value.strip())
    return True


def _apply_ours(event: IcsReminder, name: str, value: str) -> bool:
    """What only this app's own export writes; False for any other property."""
    if name == "X-TESSELLATE-ID":
        event.override_id = _own_id(value)
    elif name == "X-TESSELLATE-REPEAT":
        event.was_monthly = value.lower() == "monthly"
        event.own_rule = value if recognise_reminders.STORED_RULE.fullmatch(value) else ""
    elif name == "X-TESSELLATE-RRULE":
        event.own_written = value.upper()
    elif name == "X-TESSELLATE-ZONE":
        event.own_zone = value
    elif name == "X-TESSELLATE-KIND":
        event.kind = value.lower()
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
        event.uid = value.strip()
        event.own_id = _own_id(event.uid)


#: The series of one UID an exception is tried against; a calendar that splits one has two or three.
MOST_SERIES_A_UID = 8

#: The parts of a calendar file that become a reminder, and what each is called.
_WHAT = {"VEVENT": "event", "VTODO": "to-do"}


def read(text: str, tz_offset_minutes: int = 0, zone=None, now: datetime | None = None) -> IcsReading:  # noqa: ANN001
    """Every VEVENT and VTODO in `text`, each a reminder or a line in `skipped`. `now` (naive UTC) brings a series of
    another calendar to its next time; without it every series stays at its first."""
    #: `zone` knows when the person's clocks change; the offset alone is only today's.
    local = zone or timezone(timedelta(minutes=tz_offset_minutes))
    reading = IcsReading()
    _close(_events(text, local), reading, local, now or datetime.min)
    return reading


def _events(text: str, local) -> list[IcsReminder]:  # noqa: ANN001
    """The file's events and to-dos as written, each with what was wrong with a line of it."""
    found: list[IcsReminder] = []
    event: IcsReminder | None = None
    in_alarm = False
    lines = [(number, *_split(line)) for number, line in _unfold(text)]
    #: Read first: nothing says a zone is written above the events that name it.
    zones = ics_zones.written_zones((name, value) for _, name, _, value in lines)
    for number, name, params, value in lines:
        word = value.upper()
        if name in ("BEGIN", "END") and word == "VALARM":
            in_alarm = name == "BEGIN"
        elif name == "BEGIN" and word in _WHAT:
            event, in_alarm = IcsReminder(line=number, what=_WHAT[word], zones=zones), False
        elif name == "END" and word in _WHAT and event is not None:
            found.append(event)
            event = None
        elif event is not None and not event.problem:
            _read_line(event, number, (name, params, value), local, in_alarm)
    return found


def _read_line(event: IcsReminder, number: int, line: tuple, local, in_alarm: bool) -> None:  # noqa: ANN001
    name, params, value = line
    try:
        _apply(event, name, params, value, local, in_alarm)
    except _UnknownZone:
        zone = params.get("TZID", "")[:60]
        event.problem = f"line {number}: the time zone {zone!r} is not one this can read"
    except (ValueError, OverflowError):
        event.problem = f"line {number}: {name} {value.strip()[:40]!r} is not a date this can read"


def _close(found: list[IcsReminder], reading: IcsReading, local, now: datetime) -> None:  # noqa: ANN001
    """Each event checked and placed in time. A series leaves out the times other events of its UID stand for."""
    own = _exceptions(found)
    work = ics_series.Work()
    for event in found:
        problem = event.problem or _missing(event)
        if not problem:
            try:
                problem = _placed(event, own.pop(id(event), []), local, now, work)
            except ics_series.Unreadable as exc:
                problem = f"line {event.line}: {exc.why()}"
            except (ValueError, OverflowError, TypeError, KeyError):
                problem = f"line {event.line}: the {event.what} has a date this cannot work with"
        if problem is None:  # one cancelled time of a series: left out of it, nothing to say
            continue
        if problem:
            reading.skipped.append({"line": event.line, "text": event.text, "reason": problem})
        else:
            reading.events.append(event)


def _exceptions(found: list[IcsReminder]) -> dict[int, list]:
    """Each series' own exceptions, by the series' `id()`: the events of its UID that stand for one time of it. Where
    two series share a UID, a time goes to the one that has it, and one neither has goes to the first."""
    series: dict[str, list] = {}
    for event in found:
        if event.uid and not event.instead_of and (event.rule or event.added):
            series.setdefault(event.uid, []).append(event)
    work, tests, own = ics_series.Work(), {}, {}
    for event in found:
        heads = series.get(event.uid) if event.instead_of else None
        if heads:
            holder = _holder(heads, event.instead_of, work, tests) if len(heads) > 1 else heads[0]
            own.setdefault(id(holder), []).append(event)
    return own


def _holder(heads: list, anchor: tuple, work, tests: dict) -> IcsReminder:  # noqa: ANN001
    """The series of one UID that has a time at this exception's; `tests` keeps each rule's walk for the next one."""
    for head in heads[:MOST_SERIES_A_UID]:
        if head.due_at is None:
            continue
        moment = _moment(anchor, head.anchor)
        if moment == head.due_at:
            return head
        if id(head) not in tests:
            tests[id(head)] = ics_series.holding(head.rule, *head.anchor[:2], work)
        if tests[id(head)](moment):
            return head
    return heads[0]


def _missing(event: IcsReminder) -> str:
    if not event.text and not (event.instead_of and event.cancelled):
        return f"line {event.line}: the {event.what} has no summary"
    if event.due_at is None and not event.cancelled:
        return f"line {event.line}: the {event.what} has no {'start' if event.what == 'event' else 'due date'}"
    return ""


def _moment(anchor: tuple, of: tuple) -> datetime:
    """An exception's time as naive UTC: one given as a date alone is that day at the series' own time."""
    wall, zone, day_only = anchor
    if day_only:
        wall, zone = datetime.combine(wall.date(), of[0].time()), of[1]
    return ics_series.utc(wall, zone)


def _placed(event: IcsReminder, others: list[IcsReminder], local, now: datetime, work) -> str | None:  # noqa: ANN001
    """When this event is on: "" and `event` filled in, else why it is left out (None for nothing worth saying)."""
    if event.cancelled:
        return None if event.instead_of else f"line {event.line}: cancelled in the calendar"
    anchor = _whole_days(event, local)
    if event.instead_of:  # one time of a series, on its own
        event.rule, event.own_id, event.once = "", event.override_id, event.from_here_on
        return ""
    if not (event.rule or event.added):
        return ""
    mine, kept = _home(event, local)
    if _own_repeat(event, anchor, others, mine, now):
        event.repeat_zone = kept
        return ""
    series, cut, out = _series(event, anchor, others, mine, now, work)
    if series is None or (cut and series.due_at >= cut):
        return f"line {event.line}: the repeat is already over"
    _put(event, series, cut, series.zone or kept, local)
    if event.recurring != "none":
        event.skips = _skips(event, out, anchor, others, ics_zones.series_zone(event.repeat_zone, local), now)
    return ""


def _home(event: IcsReminder, local) -> tuple:  # noqa: ANN001
    """The clock the file's repeat is read for and the zone it keeps: this app's own export names them, else the person's."""
    zone = ics_zones.zone_named(event.own_zone) if event.own_zone and event.own_id else None
    return (zone, ics_zones.zone_key(zone)) if zone else (local, None)


def _put(event: IcsReminder, series: ics_series.Series, cut: datetime | None, zone: str | None, local) -> None:  # noqa: ANN001
    """The series onto the event; `zone` is the one its repeat keeps, when not the person's."""
    start = event.due_at
    if event.end_at:
        event.end_at = event_times.moved_end(start, event.end_at, series.due_at, ics_zones.series_zone(zone, local))
    event.due_at, event.recurring, event.repeat_day, event.once = series.due_at, series.recurring, series.repeat_day, series.once
    if event.was_monthly:  # only the day's own rule is put back: a calendar may have changed the repeat since
        event.recurring = re.sub(r"^FREQ=MONTHLY;BYMONTHDAY=(29|30|31)$", "monthly", event.recurring)
    if cut:
        event.recurring, event.repeat_day, event.once = "none", None, True
    event.repeat_zone = zone if event.recurring != "none" else None


def _own_repeat(event: IcsReminder, anchor: tuple, others: list[IcsReminder], local, now: datetime) -> bool:  # noqa: ANN001
    """This app's own series, put back as it was stored while the file's RRULE is still the one written for it; False
    otherwise. The file's EXDATEs hold the holidays too, which the rule leaves out by itself, so only the days it would
    have rung on are kept as skips."""
    if not (event.own_id and event.own_rule and event.rule == event.own_written):
        return False
    event.recurring = event.own_rule
    #: "The 28th to the 31st, the last of them" and "the last day" both name the day the repeat means.
    days = re.search(r"BYMONTHDAY=([\d,-]+)", event.own_written)
    if days and event.recurring.startswith("FREQ=MONTHLY") and "BYMONTHDAY" not in event.recurring:
        day = 31 if days[1] == "-1" else int(days[1].split(",")[-1])
        event.repeat_day = day if day > 28 else None
    out = {_moment(one, anchor) for one in [*event.excluded, *(other.instead_of for other in others)]}
    parts = dict(part.split("=", 1) for part in event.recurring.split(";"))
    kept = event_times.skipped(_skips(event, out, anchor, others, local, now))
    event.skips = event_times.kept_skips({day: to for day, to in kept.items() if to or not repeat_exceptions.skipped(day, parts)})
    return True


def _skips(event: IcsReminder, out: set, anchor: tuple, others: list[IcsReminder], local, now: datetime) -> str | None:  # noqa: ANN001
    """The coming days the series leaves out, on the clock it is counted by (`local`), a moved one saying where it went."""
    moved = {}
    for other in others:
        if not (other.cancelled or other.from_here_on or other.problem) and other.due_at:
            _whole_days(other, local)
            moved[_moment(other.instead_of, anchor)] = f"{other.due_at:%Y%m%dT%H%M%SZ}"
    #: One before the next time is kept too: a reminder already here may still be standing on it. Long gone ones are not.
    first = ics_series.wall_in(event.due_at, local).date()
    days = {ics_series.wall_in(moment, local).date(): moved.get(moment, "") for moment in out if moment >= now}
    return event_times.kept_skips({day: to for day, to in days.items() if day != first})


def _whole_days(event: IcsReminder, local) -> tuple:  # noqa: ANN001
    """The series' anchor, with a span of whole days read as that: it starts on its first day."""
    anchor = event.anchor
    if event.whole_from and event.end_at:
        if event.kind == "event" or event.end_at - event.whole_from > timedelta(days=1):
            event.due_at = event.whole_from
            return datetime.combine(anchor[0].date(), datetime.min.time()), local, True
        event.end_at = None
    return anchor


def _series(event: IcsReminder, anchor: tuple, others: list[IcsReminder], local, now: datetime, work) -> tuple:  # noqa: ANN001
    """The repeat from its next time (None when over), and the time from which other events stand for all of it."""
    out = {_moment(one, anchor) for one in [*event.excluded, *(other.instead_of for other in others if not other.from_here_on)]}
    cut = min((_moment(other.instead_of, anchor) for other in others if other.from_here_on), default=None)
    start = event.due_at
    after = start if event.own_id or event.done else max(start, now)
    added = [_moment(one, anchor) for one in event.added]
    if event.rule:
        return ics_series.resolve(event.rule, anchor[0], anchor[1], local, after, work, out, added), cut, out
    ahead = sorted(moment for moment in [start, *added] if moment >= after and moment not in out)
    return (ics_series.Series(ahead[0], once=True) if ahead else None), cut, out
