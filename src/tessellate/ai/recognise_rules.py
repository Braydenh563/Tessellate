"""The calendar arithmetic of a stored repeat: which days a rule falls on, the next time, and where it ends."""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

from tessellate.ai.recognise_windows import _WEEKDAY_CODES, _nth_of_month, _valid_day, public_holidays

_STORED_REPEATS = {"FREQ=DAILY": "daily", "FREQ=WEEKLY": "weekly", "FREQ=MONTHLY": "monthly"}


def _rule_parts(rule: str) -> dict:
    """An RRULE as its parts; the three stored words as the rules they are."""
    word = {v: k for k, v in _STORED_REPEATS.items()}.get(rule)
    return dict(item.split("=", 1) for item in (word or rule).split(";") if "=" in item)


#: The longest rule the store keeps (`entry/reminders.py`).
MAX_RULE = 80


class NoDayLeft(ValueError):
    """A rule whose every day is one it leaves out."""


def _real_day(year: str, month: str, day: str) -> bool:
    return month.isdigit() and day.isdigit() and 1 <= int(month) <= 12 and _valid_day(int(year), int(month), int(day))


def can_fall(rule: str) -> bool:
    """Whether a rule of the store's shape names real days and leaves some: not 99 January, not every month left out."""
    parts = _rule_parts(rule)
    out = parts.get("X-SKIP", "").split(",")
    last = parts.get("UNTIL", "20000101")
    return (
        len(rule) <= MAX_RULE
        and int(parts.get("INTERVAL", 1)) > 0
        and 1 <= int(parts.get("BYMONTHDAY", 1)) <= 31
        and ("BYSETPOS" not in parts or parts.get("BYDAY", "")[:1].isalpha())
        and _real_day(last[:4], last[4:6], last[6:])
        and all(_real_day("2000", t[:2], t[2:]) for t in out if t.isdigit())
        and len({t for t in out if re.fullmatch(r"M\d+", t)}) < 12
    )


def skipped(day: date, parts: dict) -> bool:
    """Whether a rule leaves this day out (X-SKIP): a month ("M8"), a day of every year ("1225") or a country's
    (and state's, "AU-QLD") public holidays."""
    for token in parts.get("X-SKIP", "").split(",") if parts.get("X-SKIP") else ():
        if token[0] == "M" and token[1:].isdigit():
            if day.month == int(token[1:]):
                return True
        elif token.isdigit():
            if f"{day:%m%d}" == token:
                return True
        else:
            country, _, state = token.partition("-")
            if public_holidays(country, day, day, state or None):
                return True
    return False


def _placed_day(year: int, month: int, parts: dict) -> date | None:
    """The day BYSETPOS names among a month's BYDAY days that are not left out: the last working day."""
    codes = parts.get("BYDAY", ",".join(_WEEKDAY_CODES)).split(",")
    days = [date(year, month, d) for d in range(1, calendar.monthrange(year, month)[1] + 1)]
    days = [d for d in days if _WEEKDAY_CODES[d.weekday()] in codes and not skipped(d, parts)]
    n = int(parts["BYSETPOS"])
    return days[n if n < 0 else n - 1] if len(days) >= abs(n) else None


def _day_fits(day: date, parts: dict) -> bool:
    """Whether a day is one a rule's parts allow."""
    if "BYSETPOS" in parts:
        return _placed_day(day.year, day.month, parts) == day
    if skipped(day, parts):
        return False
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
    if re.match(r"-?\d", code):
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
    allows (`Reminder.repeat_day`). `NoDayLeft` when it leaves out every day it falls on."""
    parts = _rule_parts(rule)
    anchor = day_of_month or after.day
    for _ in range(800):  # past a skipped month of a daily rule, or a year of skipped months
        after = _step(after, parts, anchor)
        if "BYSETPOS" in parts or not skipped(after.date(), parts):
            return after
    raise NoDayLeft(rule)


def _step(after: datetime, parts: dict, day_of_month: int) -> datetime:
    """One step of the rule, days left out not considered."""
    interval = int(parts.get("INTERVAL", 1))
    freq = parts.get("FREQ", "DAILY")
    if "BYSETPOS" in parts:
        year, month = after.year, after.month
        for _ in range(60):
            year, month = year + (month - 1 + interval) // 12, (month - 1 + interval) % 12 + 1
            if day := _placed_day(year, month, parts):
                return datetime.combine(day, after.timetz())
        raise NoDayLeft(parts["BYSETPOS"])
    if freq == "MONTHLY":
        return _add_months(after, interval, parts, day_of_month)
    if freq == "YEARLY":
        return _add_months(after, 12 * interval, parts, day_of_month)
    if freq == "WEEKLY" and "," in parts.get("BYDAY", ""):
        kept = {k: v for k, v in parts.items() if k != "X-SKIP"}  # `next_occurrence` steps over what is left out
        day = next(after.date() + timedelta(days=n) for n in range(1, 8) if _day_fits(after.date() + timedelta(days=n), kept))
        if day.weekday() <= after.weekday():  # the next week named: "every other Monday and Thursday" misses one
            day += timedelta(weeks=interval - 1)
        return datetime.combine(day, after.timetz())
    return after + timedelta(days=interval * (7 if freq == "WEEKLY" else 1))


def leaving_out(rule: str, tokens: str) -> str:
    """A stored rule with these days left out too (X-SKIP), which goes before its end."""
    head, until, last = {v: k for k, v in _STORED_REPEATS.items()}.get(rule, rule).partition(";UNTIL=")
    joint = "," if ";X-SKIP=" in head else ";X-SKIP="
    return f"{head}{joint}{tokens}{until}{last}"


def past_end(rule: str, day: date) -> bool:
    """Whether a day is after the last one a rule runs to (UNTIL, in the person's days)."""
    last = _rule_parts(rule).get("UNTIL")
    return bool(last) and day.strftime("%Y%m%d") > last
