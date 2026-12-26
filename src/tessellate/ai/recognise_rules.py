"""The calendar arithmetic of a stored repeat: which days a rule falls on, the next time, and where it ends."""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

from tessellate.ai.repeat_exceptions import nth_of_those, skipped
from tessellate.ai.recognise_windows import _WEEKDAY_CODES, _nth_of_month, _valid_day

_STORED_REPEATS = {"FREQ=DAILY": "daily", "FREQ=WEEKLY": "weekly", "FREQ=MONTHLY": "monthly"}


def _rule_parts(rule: str) -> dict:
    """An RRULE as its parts; the three stored words as the rules they are."""
    word = {v: k for k, v in _STORED_REPEATS.items()}.get(rule)
    return dict(item.split("=", 1) for item in (word or rule).split(";") if "=" in item)


def _day_fits(day: date, parts: dict) -> bool:
    """Whether a day is one a rule falls on, its left-out months and holidays aside."""
    if "BYSETPOS" in parts:
        return not skipped(day, {k: v for k, v in parts.items() if k != "HOLIDAYS"}) and (
            nth_of_those(day.year, day.month, parts) == day
        )
    return _on_pattern(day, parts) and not skipped(day, parts)


def _on_pattern(day: date, parts: dict) -> bool:
    """Whether a day is one a rule's BYDAY and BYMONTHDAY allow."""
    codes = parts.get("BYDAY", "").split(",") if parts.get("BYDAY") else []
    if any(re.match(r"-?\d", c) for c in codes):
        return any(_nth_of_month(day.year, day.month, c) == day for c in codes)
    if codes and _WEEKDAY_CODES[day.weekday()] not in codes:
        return False
    #: The 31st of a shorter month is its last day, where `_add_months` lands too.
    return "BYMONTHDAY" not in parts or day.day == min(int(parts["BYMONTHDAY"]), calendar.monthrange(day.year, day.month)[1])


def _add_months(at: datetime, months: int, parts: dict, day_of_month: int | None = None) -> datetime:
    """`at` moved on whole months, landing on the rule's day in that month.
    `day_of_month` is the day the repeat means when `at` was clamped by a
    shorter month (31 January -> 28 February -> 31 March)."""
    month0 = at.month - 1 + months
    year, month = at.year + month0 // 12, month0 % 12 + 1
    code = parts.get("BYDAY", "")
    if "BYSETPOS" in parts:
        day = nth_of_those(year, month, parts) or date(year, month, 1)
    elif re.match(r"-?\d", code):
        day = _nth_of_month(year, month, code)
    else:
        want = int(parts.get("BYMONTHDAY", day_of_month or at.day))
        day = date(year, month, max(d for d in range(1, want + 1) if _valid_day(year, month, d)))
    return datetime.combine(day, at.timetz())


def next_occurrence(rule: str, after: datetime, day_of_month: int | None = None) -> datetime:
    """The next time a stored repeat ("weekly", or a rule `stored_repeat`
    keeps) falls after `after`, at `after`'s time of day: what completing a
    repeating reminder rolls it on to (`routes_reminders`). `day_of_month`
    is the anchor a monthly or yearly repeat returns to when the month
    allows (`Reminder.repeat_day`)."""
    parts = _rule_parts(rule)
    at = _step(parts, after, day_of_month)
    if not parts.keys() & {"BYMONTH", "HOLIDAYS", "NOTON"}:
        return at
    left = _left(parts)
    for _ in range(1000):  # past the days left out; bounded, for a rule that leaves every one out
        if not skipped(at.date(), left):
            break
        at = _step(parts, at, day_of_month)
    return at


def _left(parts: dict) -> dict:
    """What a step may still land on and must pass over: a working day's holidays are already out of the count."""
    return {k: v for k, v in parts.items() if k != "HOLIDAYS" or "BYSETPOS" not in parts}


def _step(parts: dict, after: datetime, day_of_month: int | None) -> datetime:
    """One turn of the rule after `after`, left-out days and all."""
    interval = max(1, int(parts.get("INTERVAL", 1)))  # a row stored before the store refused 0 still moves on
    freq = parts.get("FREQ", "DAILY")
    if freq == "MONTHLY":
        return _add_months(after, interval, parts, day_of_month)
    if freq == "YEARLY":
        return _add_months(after, 12 * interval, parts, day_of_month)
    if freq == "WEEKLY" and "," in parts.get("BYDAY", ""):
        day = next(after.date() + timedelta(days=n) for n in range(1, 8) if _on_pattern(after.date() + timedelta(days=n), parts))
        if day.weekday() <= after.weekday():  # the next week named: "every other Monday and Thursday" misses one
            day += timedelta(weeks=interval - 1)
        return datetime.combine(day, after.timetz())
    return after + timedelta(days=interval * (7 if freq == "WEEKLY" else 1))


def phase(rule: str, at: datetime) -> tuple:
    """What every time of one series shares, on the person's clock: two times that differ here are not one series."""
    parts = _rule_parts(rule)
    interval, freq = max(1, int(parts.get("INTERVAL", 1))), parts.get("FREQ", "DAILY")
    if freq in ("MONTHLY", "YEARLY"):
        months = interval * (12 if freq == "YEARLY" else 1)
        nth = re.match(r"-?\d", parts.get("BYDAY", ""))
        #: The 29th to the 31st stand on a shorter month's last day, so they count as the 28th. A last or first working
        #: day (BYSETPOS) is another date each month, so its date says nothing.
        day = 0 if "BYSETPOS" in parts else at.weekday() if nth else min(at.day, 28)
        return (at.time(), (at.year * 12 + at.month) % months, day)
    if freq == "WEEKLY" and "," in parts.get("BYDAY", ""):
        return (at.time(), (at.toordinal() - at.weekday() - 1) // 7 % interval)
    return (at.time(), at.toordinal() % (interval * (7 if freq == "WEEKLY" else 1)))


def past_end(rule: str, day: date) -> bool:
    """Whether a day is after the last one a rule runs to (UNTIL, in the person's days)."""
    last = _rule_parts(rule).get("UNTIL")
    return bool(last) and day.strftime("%Y%m%d") > last
