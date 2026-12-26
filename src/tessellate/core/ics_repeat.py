"""A calendar's repeat as the store keeps it, and a series begun long ago brought to its next time.

Google, Outlook and Apple each write the same repeat their own way ("FREQ=WEEKLY;WKST=MO;UNTIL=20270301T125959Z;
BYDAY=TU", "FREQ=WEEKLY;COUNT=10;INTERVAL=1;BYDAY=MO"). Read word for word, only this app's own spelling was kept: every
other series came in once, without a word about it, dated the day it began."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from tessellate.ai import recognise_reminders, recognise_rules

_ORDER = ("FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "UNTIL")
#: A count past this is stepped no further: twenty years of weekdays.
_MOST = 5200


def _last_day(value: str, zone, as_written: bool) -> str:  # noqa: ANN001
    """UNTIL as a day where the event is: a `Z` moment is UTC, except this app's own, which is the day itself."""
    if as_written or not value.endswith("Z"):
        return value[:8]
    moment = datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return moment.astimezone(zone).strftime("%Y%m%d")


def _simplest(parts: dict[str, str], start: datetime) -> None:
    """Drop what the start already says, and say in the store's words what a calendar says in more."""
    parts.pop("WKST", None)
    if parts.get("INTERVAL") == "1":
        del parts["INTERVAL"]
    if parts.get("BYMONTHDAY") == "-1":
        parts["BYMONTHDAY"] = "31"  # the last day: the store's 31st is the month's end in a shorter one
    if days := parts.pop("BYDAY", "").replace("+", ""):
        parts["BYDAY"] = days
        _weekdays(parts, days)
    if parts["FREQ"] == "YEARLY":
        _yearly(parts, start)


def _weekdays(parts: dict[str, str], days: str) -> None:
    """A repeat on named weekdays: weekly, a numbered one of the month, or a part (`BYWEEK`) the store cannot say."""
    if parts["FREQ"] == "MONTHLY" and len(days) == 2 and re.fullmatch(r"-1|[1-4]", parts.get("BYSETPOS", "")):
        parts["BYDAY"] = parts.pop("BYSETPOS") + days  # Outlook's "last Friday"
    elif re.search(r"\d", days) or parts["FREQ"] == "WEEKLY":
        return
    elif parts["FREQ"] in ("DAILY", "MONTHLY") and not set(parts) & {"INTERVAL", "BYMONTHDAY"}:
        parts["FREQ"] = "WEEKLY"  # "daily, on weekdays", "every Monday of the month"
    else:
        parts["BYWEEK"] = days


def _yearly(parts: dict[str, str], start: datetime) -> None:
    """A yearly repeat in its start's own month is the start said again; a weekday of the whole year is not one kept."""
    if parts.get("BYMONTH") == str(start.month):
        del parts["BYMONTH"]
        if parts.get("BYMONTHDAY") == str(start.day):
            del parts["BYMONTHDAY"]
    elif "BYDAY" in parts:
        parts["BYYEARDAY"] = parts["BYDAY"]


def stored(rule: str, start: datetime, own: bool = False) -> str | None:
    """The `recurring` value for a calendar's RRULE, "none" for a series of one, or None when it cannot be kept.
    `start` is the first time, in the event's own zone."""
    parts = dict(item.split("=", 1) for item in rule.strip().upper().split(";") if "=" in item)
    if "FREQ" not in parts:
        return None
    _simplest(parts, start)
    until, count = parts.pop("UNTIL", ""), parts.pop("COUNT", "")
    if set(parts) - set(_ORDER):
        return None
    kept = recognise_reminders.stored_repeat(";".join(f"{key}={parts[key]}" for key in _ORDER if key in parts))
    if kept is None or not (until or count):
        return kept
    if count == "1":
        return "none"
    last = _last_day(until, start.tzinfo, own) if until else _nth(kept, start, int(count))
    whole = next((k for k, v in recognise_rules._STORED_REPEATS.items() if v == kept), kept)
    return recognise_reminders.stored_repeat(f"{whole};UNTIL={last}") if last else kept


def _nth(rule: str, start: datetime, count: int) -> str:
    """The day of the last of `count` times, or "" for a series too long to have an end that matters."""
    if count > _MOST:
        return ""
    at = start
    for _ in range(count - 1):
        at = recognise_rules.next_occurrence(rule, at, start.day)
    return at.strftime("%Y%m%d")


def next_time(rule: str, start: datetime, now: datetime) -> datetime | None:
    """The series' first time at or after `now`, on its own clock, or None when it has ended. A series begun ten years
    ago lands on its next time, not ten years overdue."""
    if start >= now:
        return start
    parts = recognise_rules._rule_parts(rule)
    unit = {"DAILY": 1, "WEEKLY": 7}.get(parts.get("FREQ", ""))
    at = start
    if unit:  # whole turns at once: a daily series from 2010 is not walked day by day
        turn = unit * int(parts.get("INTERVAL", 1))
        at += timedelta(days=max(0, (now - start).days // turn - 1) * turn)
    while at < now:
        at = recognise_rules.next_occurrence(rule, at, start.day)
    return None if recognise_rules.past_end(rule, at.date()) else at


def same_series(rule: str, one: datetime, other: datetime) -> bool:
    """Whether two times of one rule are the same series: Monday's yoga is not Thursday's, though both are weekly."""
    parts = recognise_rules._rule_parts(rule)
    if "BYDAY" in parts or parts.get("FREQ") == "DAILY":
        return True
    apart = round((one - other) / timedelta(days=1))
    if parts.get("FREQ") == "WEEKLY":
        return apart % 7 == 0
    days: tuple[date, date] = (one.date(), other.date())
    return days[0].day == days[1].day or min(d.day for d in days) >= 28
