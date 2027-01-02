"""A calendar file's repeat, walked where it was written and kept only where a reminder rings at the same moments.

`dateutil` walks the RRULE on the clock of the zone the file names (WKST, BYSETPOS, COUNT, months it skips, all as
RFC 5545 has them). The store can hold only its own few shapes, stepped on one clock
(`recognise_rules.next_occurrence`), so a shape is offered from the first real time and then stepped beside the real
series: on the person's clock, else on the file's own, the zone then kept with the reminder. Kept when every moment
agrees, else the event comes in once, at its next real time. Never a wrong day or time.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from dateutil.rrule import rrulestr

from tessellate.ai import event_times, recognise_reminders, recognise_rules
from tessellate.core.ics_zones import zone_key

#: The instances one file may be walked through, about four seconds of work; past it a repeat is not checked and
#: its event comes in once.
MAX_WORK = 400_000
#: How far a shape is stepped beside the real series, in years: past every clock change and leap day it could miss.
_CHECKED_YEARS = {"DAILY": 2, "WEEKLY": 2, "MONTHLY": 28, "YEARLY": 40}
_PERIOD_DAYS = {"DAILY": 1, "WEEKLY": 7, "MONTHLY": 31, "YEARLY": 366}
_SHORT = {"HOURLY": 3600, "MINUTELY": 60, "SECONDLY": 1}
_CODES = recognise_rules._WEEKDAY_CODES
_NUMBERS = {"INTERVAL": (1, 1000), "COUNT": (1, 10_000_000), "BYMONTHDAY": (-31, 31), "BYMONTH": (1, 12),
            "BYSETPOS": (-366, 366), "BYHOUR": (0, 23), "BYMINUTE": (0, 59), "BYSECOND": (0, 59)}


#: Why a rule's next time cannot be worked out, as the import's list says it. An `Unreadable` carries the key, so no
#: exception's own text reaches an answer.
WHY = {
    "unknown": "its repeat is not one this can read",
    "no-day": "its repeat names a day no month has",
    "too-many": "the file has too many repeats to work out",
    "never": "its repeat never comes round",
    "past": "its repeat cannot be kept and its first time is past",
}


class Unreadable(ValueError):
    """A rule whose next time cannot be worked out; its first argument is a key of `WHY`."""

    def why(self) -> str:
        return WHY.get(self.args[0] if self.args else "", WHY["unknown"])


@dataclass
class Work:
    """What is left of a file's cap, what of it went on days that never came, and the answers already worked out for a
    series like one before."""

    left: int = MAX_WORK
    missed: int = 0
    seen: dict = field(default_factory=dict)


@dataclass
class Series:
    due_at: datetime
    recurring: str = "none"
    repeat_day: int | None = None
    once: bool = False
    #: The zone the repeat is stepped in, when the person's clock cannot hold it (`ics_zones.zone_key`).
    zone: str | None = None


def utc(wall: datetime, zone) -> datetime:  # noqa: ANN001
    return wall.replace(tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)


def wall_in(moment: datetime, zone) -> datetime:  # noqa: ANN001
    return moment.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)


def _numbers_fit(parts: dict[str, str]) -> bool:
    for key, (low, high) in _NUMBERS.items():
        if key not in parts:
            continue
        numbers = [int(n) for n in parts[key].split(",")]
        if any(not low <= n <= high or (n == 0 and key in ("BYMONTHDAY", "BYSETPOS")) for n in numbers):
            return False
    return True


def _days_fit(parts: dict[str, str]) -> bool:
    return all(re.fullmatch(r"([+-]?[1-9]\d?)?(MO|TU|WE|TH|FR|SA|SU)", day) for day in parts.get("BYDAY", "MO").split(","))


def _no_such_day(parts: dict[str, str]) -> bool:
    """A day none of the named months has would be looked for until the year 9999."""
    months = [int(m) for m in parts.get("BYMONTH", "1").split(",")]
    longest = max(calendar.monthrange(2028, m)[1] for m in months)
    return "BYMONTHDAY" in parts and all(abs(int(d)) > longest for d in parts["BYMONTHDAY"].split(","))


def _parts(rule: str) -> dict[str, str]:
    """A rule's parts, each checked: a zero step, a day no month has or a word this does not know is Unreadable."""
    parts = dict(part.split("=", 1) for part in rule.upper().split(";") if "=" in part)
    known = {"FREQ", "UNTIL", "BYDAY", "WKST", *_NUMBERS}
    unknown = set(parts) - known or parts.get("FREQ") not in {*_PERIOD_DAYS, *_SHORT}
    if unknown or not (_numbers_fit(parts) and _days_fit(parts)) or (parts["FREQ"] == "DAILY" and "BYSETPOS" in parts):
        raise Unreadable("unknown")
    if _no_such_day(parts):
        raise Unreadable("no-day")
    return parts


def _filled(parts: dict[str, str], start: datetime) -> dict[str, str]:
    """The days a rule takes from its start, written out, so it can be walked from a later period."""
    out = dict(parts)
    if out["FREQ"] == "WEEKLY" and "BYDAY" not in out and "BYMONTHDAY" not in out:
        out["BYDAY"] = _CODES[start.weekday()]
    if out["FREQ"] in ("MONTHLY", "YEARLY") and "BYDAY" not in out and "BYMONTHDAY" not in out:
        out["BYMONTHDAY"] = str(start.day)
        if out["FREQ"] == "YEARLY":
            out.setdefault("BYMONTH", str(start.month))
    return out


class _Walk:
    """One rule from one start, on the clock it was written by."""

    def __init__(self, rule: str, start: datetime, zone, work: Work) -> None:  # noqa: ANN001
        self.said = _parts(rule)
        self.start, self.zone, self.work = start, zone, work
        self.freq = self.said["FREQ"]
        self.interval = int(self.said.get("INTERVAL", 1))
        self.parts = _filled(self.said, start)
        self.until = self._until(self.parts.pop("UNTIL", None))
        self.named_end = self.until
        if self.freq not in _SHORT and self._per_period() is None:
            self._must_come()
        count = self.parts.pop("COUNT", None)
        if count and self.freq not in _SHORT:
            self.until = self._counted(int(count))

    def _until(self, value: str | None) -> datetime | None:
        if not value:
            return None
        if value.endswith("Z"):
            try:
                return wall_in(datetime.strptime(value, "%Y%m%dT%H%M%SZ"), self.zone)
            except OverflowError:  # the calendar's last day, a day later where the event is: no end
                return None
        if "T" in value:
            return datetime.strptime(value, "%Y%m%dT%H%M%S")
        return datetime.strptime(value, "%Y%m%d").replace(hour=23, minute=59, second=59)

    def _must_come(self) -> None:
        """Unreadable for a rule that names no day at all ("Tuesdays, every seventh day from a Monday"). dateutil looks
        for one up to the year 9999 and `until` does not stop it, so it is looked for first from the same date a whole
        number of 400 year cycles on, where the calendar is the same and the years left are few."""
        rule = ";".join(f"{key}={value}" for key, value in self.parts.items())
        key = ("comes", rule, self.start)
        if key not in self.work.seen:
            if self.work.missed > MAX_WORK // 2:
                raise Unreadable("too-many")
            far = self.start.replace(year=self.start.year + max(0, (9899 - self.start.year) // 400) * 400)
            first = next(iter(rrulestr(rule, dtstart=far)), None)
            #: A day walked costs about a fifth of a time yielded.
            walked = ((first or datetime.max) - far).days // 5
            self.work.left -= walked
            self.work.missed += 0 if first else walked
            self.work.seen[key] = first is not None
        if not self.work.seen[key]:
            raise Unreadable("never")

    def _steps(self, since: datetime, at: datetime) -> int:
        """The periods dateutil went through to get from `since` to `at`: what a time costs, not one a time."""
        return max(1, (at - since).days // (_PERIOD_DAYS[self.freq] * self.interval))

    def _period(self, number: int) -> datetime:
        """The first moment of the walk's `number`th period after the start's own (0 is the start)."""
        if not number:
            return self.start
        step = number * self.interval
        if self.freq == "DAILY":
            return self.start + timedelta(days=step)
        if self.freq == "WEEKLY":
            first = _CODES.index(self.parts.get("WKST", "MO"))
            return self.start + timedelta(days=7 * step - (self.start.weekday() - first) % 7)
        if self.freq == "MONTHLY":
            month = self.start.month - 1 + step
            return self.start.replace(year=self.start.year + month // 12, month=month % 12 + 1, day=1)
        return self.start.replace(year=self.start.year + step, month=1, day=1)

    def _before(self, at: datetime) -> int:
        """A period safely before `at`, by arithmetic."""
        if self.freq == "DAILY":
            gone = (at.date() - self.start.date()).days
        elif self.freq == "WEEKLY":
            gone = (at.date() - self.start.date()).days // 7
        elif self.freq == "MONTHLY":
            gone = (at.year - self.start.year) * 12 + at.month - self.start.month
        else:
            gone = at.year - self.start.year
        return max(0, gone // self.interval - 1)

    def _from(self, begin: datetime, until: datetime):  # noqa: ANN202
        rule = ";".join(f"{key}={value}" for key, value in self.parts.items())
        return rrulestr(rule, dtstart=begin).replace(until=until)

    def between(self, first: datetime, last: datetime):  # noqa: ANN201
        """The rule's times from `first` to `last`, without walking the years before them."""
        last = min(last, self.until) if self.until else last
        if last < first:
            return
        begin = self._period(self._before(first))
        walked = begin
        for at in self._from(begin, last):
            self.work.left -= self._steps(walked, at)
            walked = at
            if at >= first and at >= self.start:
                yield at
        self.work.left -= self._steps(walked, max(walked, last))

    def _per_period(self) -> int | None:
        """How many times every period holds, when they all hold the same; else None."""
        parts = self.parts
        if "BYSETPOS" in parts or any("," in parts.get(key, "") for key in ("BYHOUR", "BYMINUTE", "BYSECOND")):
            return None
        if self.freq == "DAILY":
            return None if {"BYDAY", "BYMONTHDAY", "BYMONTH"} & set(parts) else 1
        if self.freq == "WEEKLY":
            days = parts.get("BYDAY", "")
            plain = not ({"BYMONTHDAY", "BYMONTH"} & set(parts)) and not re.search(r"\d", days)
            return len(set(days.split(","))) if plain else None
        return 1 if self._one_a_period() else None

    def _one_a_period(self) -> bool:
        """A monthly rule, or a yearly one in one named month, that holds exactly one day."""
        parts, days, month_days = self.parts, self.parts.get("BYDAY", ""), self.parts.get("BYMONTHDAY", "")
        steady_day = bool(re.fullmatch(r"-1|[1-9]|1\d|2[0-8]", month_days)) and not days
        steady_nth = bool(re.fullmatch(r"(-1|\+?[1-4])[A-Z]{2}", days)) and not month_days
        months = "BYMONTH" not in parts if self.freq == "MONTHLY" else bool(re.fullmatch(r"\d\d?", parts.get("BYMONTH", "")))
        return months and (steady_day or steady_nth)

    def _counted(self, count: int) -> datetime | None:
        """A COUNT as the time of its last one; None when it is past the calendar's end."""
        try:
            per = self._per_period()
            if per:
                head = list(self._from(self.start, self._period(1) - timedelta(seconds=1)))
                if count <= len(head):
                    return head[count - 1]
                whole, rest = divmod(count - len(head) - 1, per)
                held = self._from(self._period(whole + 1), self._period(whole + 2) - timedelta(seconds=1))
                return list(held)[rest]
            at, walked = None, self.start
            for seen, at in enumerate(self._from(self.start, datetime.max), start=1):
                self.work.left -= self._steps(walked, at)
                walked = at
                if seen == count:
                    return at
                if self.work.left < 0:
                    raise Unreadable("too-many")
            return at
        except OverflowError:
            return None

    def moments(self, after: datetime, years: int, out: set[datetime], extra: list[datetime]):  # noqa: ANN201
        """The series' real moments (UTC) from `after`, the excluded ones left out, the added ones and the start in."""
        first = wall_in(after, self.zone) - timedelta(days=1)
        last = first + timedelta(days=366 * years)
        others = sorted({moment for moment in [utc(self.start, self.zone), *extra] if moment >= after and moment not in out})
        taken = 0
        for wall in self.between(first, last):
            moment = utc(wall, self.zone)
            while taken < len(others) and others[taken] <= moment:
                if others[taken] != moment:
                    yield others[taken]
                taken += 1
            if moment >= after and moment not in out:
                yield moment
        yield from others[taken:]

    def last_day_before_end(self, out: set[datetime], mine, at_time: time) -> date | None:  # noqa: ANN001
        """The person's last day of the series, or None for one with no end: the day its UNTIL names when a time of
        `at_time` still falls inside it there, and never before the day of its last time."""
        if self.until is None:
            return None
        back = timedelta(days=_PERIOD_DAYS[self.freq] * self.interval * 3 + 3)
        while True:
            first = max(self.start, self.until - back) if self.until - self.start > back else self.start
            times = [utc(at, self.zone) for at in self.between(first, self.until)]
            times = [at for at in times if at not in out]
            if times or first == self.start:
                break
            back *= 4
        last = wall_in(times[-1] if times else utc(self.start, self.zone), mine).date()
        if self.named_end is None:
            return last
        end = wall_in(utc(self.named_end, self.zone), mine)
        return max(last, end.date() if end.time() >= at_time else end.date() - timedelta(days=1))


def _moved(days: str, shift: int) -> str:
    """Plain weekdays moved onto the person's side of midnight."""
    if not (days and all(day in _CODES for day in days.split(","))):
        return days
    return ",".join(_CODES[(_CODES.index(day) + shift) % 7] for day in days.split(","))


def _nth(said: dict[str, str]) -> re.Match | None:
    """Which weekday of the month the rule means ("2TU", or BYSETPOS beside plain days)."""
    days, position = said.get("BYDAY", ""), said.get("BYSETPOS", "")
    named = re.match(r"([+-]?\d)", days)
    if named or not (days and re.fullmatch(r"-?[1-4]", position)):
        return named
    return re.match(r"(-?\d)", position)


def _month_shapes(walk: _Walk, first: datetime) -> list[tuple[str, int]]:
    said = walk.said
    head = f"FREQ={walk.freq}" + (f";INTERVAL={walk.interval}" if walk.interval > 1 else "")
    month_end = first.day == calendar.monthrange(first.year, first.month)[1]
    anchors = [first.day, *(day for day in (31, 30, 29) if month_end and day > first.day)]
    nth = _nth(said)
    if nth:
        which = "-1" if nth[1] == "-1" else str((first.day - 1) // 7 + 1)
        return [(f"{head};BYDAY={which}{_CODES[first.weekday()]}", first.day)]
    #: A yearly "last day of February" is the store's plain "every year" on the 29th.
    if "BYMONTHDAY" in said and not (walk.freq == "YEARLY" and said["BYMONTHDAY"] == "-1"):
        shapes = [(f"{head};BYMONTHDAY={day}", day) for day in anchors]
    else:
        shapes = [(head, day) for day in anchors]
    if walk.freq == "YEARLY" and (first.month, first.day) == (2, 29):
        shapes.append(("FREQ=YEARLY;INTERVAL=4", 29))
    return shapes


def _shapes(walk: _Walk, first: datetime, shift: int) -> list[tuple[str, int]]:
    """The stored rules that could be this series, from its first time on the person's clock, each with the day of the
    month it means; `shift` is how many days their clock is ahead of the file's."""
    every_week = walk.freq == "MONTHLY" and _each_of_every_month(walk)
    if walk.freq in ("MONTHLY", "YEARLY") and not every_week:
        return _month_shapes(walk, first)
    step = f";INTERVAL={walk.interval}" if walk.interval > 1 else ""
    days = walk.said.get("BYDAY", "")
    by_day = f";BYDAY={_moved(days, shift)}" if days else ""
    if walk.freq == "DAILY":
        return [(f"FREQ=WEEKLY{by_day}" if days else f"FREQ=DAILY{step}", first.day)]
    return [(f"FREQ=WEEKLY{'' if every_week else step}{by_day}", first.day)]


def _each_of_every_month(walk: _Walk) -> bool:
    """Plain weekdays of every month ("monthly on Tuesday", naming none of them): the same days as every week."""
    days = walk.said.get("BYDAY", "")
    plain = bool(days) and all(day in _CODES for day in days.split(","))
    return plain and walk.interval == 1 and not {"BYSETPOS", "BYMONTHDAY", "BYMONTH"} & set(walk.said)


def _exact_as_it_stands(walk: _Walk) -> bool:
    """A shape that is the same series by its making, when both clocks are one: nothing to step beside."""
    said, days = walk.said, walk.said.get("BYDAY", "")
    if {"BYSETPOS", "BYMONTH", "BYHOUR", "BYMINUTE", "BYSECOND"} & set(said) or re.search(r"\d", days):
        return False
    if walk.freq == "DAILY":
        return not days and "BYMONTHDAY" not in said
    if walk.freq == "WEEKLY":
        return "BYMONTHDAY" not in said and (walk.interval == 1 or ("," not in days and said.get("WKST", "MO") == "MO"))
    if days or "BYMONTHDAY" in said:
        return False
    return walk.freq == "MONTHLY" and walk.start.day <= 28


def _steps_alike(rule: str, anchor: int, moments: list[datetime], mine, skips: set[date]) -> bool:  # noqa: ANN001
    at = wall_in(moments[0], mine)
    for moment in moments[1:]:
        at = event_times.following(rule, at, anchor, skips)
        if utc(at, mine) != moment:
            return False
    return True


def _beside(walk: _Walk, first: datetime, after: datetime, out: set[datetime], extra: list[datetime]) -> list[datetime]:
    """The real moments a shape is stepped against; none when there is no work left or they cannot show it fits."""
    if walk.work.left <= 0:
        return []
    moments = list(walk.moments(after, _CHECKED_YEARS[walk.freq], out, extra))
    if not moments or moments[0] != first:
        return []
    #: A time added later than what is stepped cannot be shown to fit; a left-out one is kept as its day.
    late = any(moment > moments[-1] + timedelta(days=366) for moment in extra if moment >= after)
    return [] if late else moments


def _on_a_clock(walk: _Walk, first: datetime, clock, moments: list[datetime] | None, out: set[datetime]) -> Series | None:  # noqa: ANN001
    """The stored shape that rings at the series' moments when stepped on `clock`, else None. No `moments`: a shape
    that is the series by its making."""
    local = wall_in(first, clock)
    shift = (local.date() - wall_in(first, walk.zone).date()).days
    skips = {wall_in(moment, clock).date() for moment in out}
    for shape, anchor in _shapes(walk, local, shift):
        stored = recognise_reminders.stored_repeat(shape)
        if stored is None or not (moments is None or (moments and _steps_alike(shape, anchor, moments, clock, skips))):
            continue
        last = walk.last_day_before_end(out, clock, local.time())
        if last:
            full = shape if stored in ("daily", "weekly", "monthly") else stored
            stored = f"{full};UNTIL={last:%Y%m%d}"
        return Series(first, stored, anchor if anchor > 28 else None)
    return None


def _kept(walk: _Walk, after: datetime, mine, out: set[datetime], extra: list[datetime]) -> Series | None:  # noqa: ANN001
    far = max(_CHECKED_YEARS[walk.freq], walk.interval * _PERIOD_DAYS[walk.freq] * 3 // 366 + 1, 12)
    first = next(walk.moments(after, far, out, extra), None)
    if first is None:
        return None
    ahead = any(moment >= after for moment in [*out, *extra])
    plain = not ahead and _exact_as_it_stands(walk)
    beside: list[datetime] | None = None
    #: The person's clock first; then the file's own, which holds a series whose clocks change on other days.
    for clock in [mine] if str(walk.zone) == str(mine) else [mine, walk.zone]:
        same = plain and str(walk.zone) == str(clock)
        if not same and beside is None:
            beside = _beside(walk, first, after, out, extra)
        if series := _on_a_clock(walk, first, clock, None if same else beside, out):
            series.zone = None if clock is mine else zone_key(clock)
            return series
    return Series(first, once=True)


def holding(rule: str, start: datetime, zone, work: Work):  # noqa: ANN001, ANN202
    """A test of whether the rule, from this start, has a time at a moment (naive UTC); never for a rule unread."""
    try:
        walk = None if re.search(r"FREQ=(HOURLY|MINUTELY|SECONDLY)", rule.upper()) else _Walk(rule, start, zone, work)
    except (ValueError, OverflowError, TypeError, KeyError, IndexError):
        walk = None

    def has(moment: datetime) -> bool:
        if walk is None or work.left <= 0:
            return False
        at = wall_in(moment, zone)
        return any(utc(one, zone) == moment for one in walk.between(at - timedelta(days=1), at + timedelta(days=1)))

    return has


def _sub_daily(rule: str, start: datetime, zone, after: datetime) -> Series | None:  # noqa: ANN001
    """An hourly or faster rule: a reminder cannot hold it; its next time is arithmetic when nothing filters it."""
    parts = _parts(rule)
    first = utc(start, zone)
    if first < after:
        if set(parts) - {"FREQ", "INTERVAL", "COUNT", "UNTIL", "WKST"}:
            raise Unreadable("past")
        step = timedelta(seconds=_SHORT[parts["FREQ"]] * int(parts.get("INTERVAL", 1)))
        gone = -((first - after) // step)
        first += gone * step
        until = parts.get("UNTIL", "")
        if gone >= int(parts.get("COUNT", gone + 1)) or (until and f"{first:%Y%m%dT%H%M%S}" > until.rstrip("Z")):
            return None
    return Series(first, once=True)


def resolve(rule: str, start: datetime, zone, mine, after: datetime, work: Work, out: set[datetime], extra: list[datetime]) -> Series | None:  # noqa: ANN001
    """The series from `after` (naive UTC) as a reminder: kept, or once at its next time; None when it is over.
    `start` is the first time on the clock of `zone`, `mine` the person's; `out` and `extra` are the excluded and
    added moments, naive UTC. Unreadable (or a plain once at the start, if that is still to come) otherwise."""
    key = (rule, start, str(zone), after, frozenset(out), tuple(extra))
    if key not in work.seen:
        try:
            if re.search(r"FREQ=(HOURLY|MINUTELY|SECONDLY)", rule.upper()):
                work.seen[key] = _sub_daily(rule, start, zone, after)
            else:
                work.seen[key] = _kept(_Walk(rule, start, zone, work), after, mine, out, extra)
        except (ValueError, OverflowError, TypeError, KeyError, IndexError) as exc:
            if utc(start, zone) < after:
                if isinstance(exc, Unreadable):
                    raise
                raise Unreadable("unknown") from exc
            work.seen[key] = Series(utc(start, zone), once=True)
    return work.seen[key]
