"""A repeat's times in a calendar file, on the person's own clock.

"Every Monday at 9" in Auckland is Sunday evening in UTC, so a rule beside a UTC time names the wrong day there and
moves an hour when the clocks change. A repeat is written in its zone, with the zone's rules beside it (RFC 5545 3.6.5).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from tessellate.ai.recognise_windows import _WEEKDAY_CODES
from tessellate.core import clock
from tessellate.core.config import loaded_users_clock

#: How many years on a zone's own rule must hold for it to be said as one rule rather than date by date.
_YEARS = 5


def utc_stamp(value: datetime) -> str:
    return clock.aware_utc(value).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


@dataclass(frozen=True)
class Written:
    """How one item's times are written: whole days, times in `zone`, or UTC when it comes once or the clock has no name."""

    due: datetime
    zone: str = ""
    days: bool = False

    @classmethod
    def of(cls, due: datetime, repeats: bool) -> "Written":
        name = getattr(loaded_users_clock(due).tzinfo, "key", "") or ""
        return cls(due, name if repeats and name not in ("UTC", "Etc/UTC") else "")

    def stamp(self, at: datetime) -> str:
        return f"{loaded_users_clock(at):%Y%m%dT%H%M%S}" if self.zone else utc_stamp(at)

    def line(self, name: str, *stamps: str) -> str:
        kind = ";VALUE=DATE" if self.days else f";TZID={self.zone}" if self.zone else ""
        return f"{name}{kind}:{','.join(stamps)}"

    def on(self, day: date) -> str:
        """The item's own time on another day of the person's calendar."""
        here = loaded_users_clock(self.due)
        if self.days:
            return f"{day:%Y%m%d}"
        return f"{day:%Y%m%d}T{here:%H%M%S}" if self.zone else utc_stamp(clock.aware_utc(self.due) + (day - here.date()))

    def until(self, last: str) -> str:
        """A repeat's last day: a day beside days, else that day's end, which RFC 5545 has in UTC."""
        if self.days:
            return last
        if not self.zone:
            return f"{last}T235959Z"
        return utc_stamp(datetime.strptime(last + "235959", "%Y%m%d%H%M%S").replace(tzinfo=ZoneInfo(self.zone)))


def _changes(zone: ZoneInfo, year: int) -> list[datetime]:
    """The moments (UTC) the zone's clocks change in a year."""
    out, at = [], datetime(year, 1, 1, tzinfo=timezone.utc)
    while at.year == year:
        after = at + timedelta(days=1)
        if at.astimezone(zone).utcoffset() != after.astimezone(zone).utcoffset():
            low, high = 0, 24 * 60
            while high - low > 1:
                middle = (low + high) // 2
                same = (at + timedelta(minutes=middle)).astimezone(zone).utcoffset() == at.astimezone(zone).utcoffset()
                low, high = (middle, high) if same else (low, middle)
            out.append(at + timedelta(minutes=high))
        at = after
    return out


def _local(zone: ZoneInfo, change: datetime) -> tuple:
    """A change as RFC 5545 says it: its wall time by the clock before it, the two offsets, the new name, summer or not."""
    before = (change - timedelta(minutes=1)).astimezone(zone)
    now = change.astimezone(zone)
    return (change + before.utcoffset()).replace(tzinfo=None), before.utcoffset(), now.utcoffset(), now.tzname(), bool(now.dst())


def _offset(gap: timedelta) -> str:
    minutes = int(gap.total_seconds() // 60)
    return f"{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02d}{abs(minutes) % 60:02d}"


def _yearly(walls: list[datetime]) -> str | None:
    """The one rule ("the last Sunday of September") every one of these falls on, or None."""
    first = walls[0]
    if any((w.month, w.weekday(), w.time()) != (first.month, first.weekday(), first.time()) for w in walls):
        return None
    if all((w + timedelta(days=7)).month != w.month for w in walls):
        nth = -1
    elif len({(w.day - 1) // 7 for w in walls}) == 1:
        nth = (first.day - 1) // 7 + 1
    else:
        return None
    return f"RRULE:FREQ=YEARLY;BYMONTH={first.month};BYDAY={nth}{_WEEKDAY_CODES[first.weekday()]}"


def _part(at: tuple, *more: str) -> list[str]:
    wall, before, now, name, summer = at
    kind = "DAYLIGHT" if summer else "STANDARD"
    return [f"BEGIN:{kind}", f"DTSTART:{wall:%Y%m%dT%H%M%S}", f"TZOFFSETFROM:{_offset(before)}", f"TZOFFSETTO:{_offset(now)}",
            f"TZNAME:{name}", *more, f"END:{kind}"]


def zone_lines(name: str, year: int) -> list[str]:
    """The VTIMEZONE of a zone for a file whose first item is in `year`: one rule a change where its years agree."""
    zone = ZoneInfo(name)
    years = [[_local(zone, c) for c in _changes(zone, y)] for y in range(year - 1, year + _YEARS)]
    lines = ["BEGIN:VTIMEZONE", f"TZID:{name}"]
    if not any(years):
        still = datetime(year, 1, 1, tzinfo=zone)
        lines += _part((datetime(1970, 1, 1), still.utcoffset(), still.utcoffset(), still.tzname(), False))
    elif len({len(y) for y in years}) == 1 and all(rules := [_yearly([at[0] for at in same]) for same in zip(*years, strict=True)]):
        for at, rule in zip(years[0], rules, strict=True):
            lines += _part(at, rule)
    else:
        for at in (at for y in years for at in y):
            lines += _part(at)
    return [*lines, "END:VTIMEZONE"]
