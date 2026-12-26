"""A calendar's repeat as the store keeps it, and a series begun long ago brought to its next time.

Google, Outlook and Apple each write the same repeat their own way ("FREQ=WEEKLY;WKST=MO;UNTIL=20270301T125959Z;
BYDAY=TU", "FREQ=WEEKLY;COUNT=10;INTERVAL=1;BYDAY=MO"). Read word for word, only this app's own spelling was kept: every
other series came in once, without a word about it, dated the day it began."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from tessellate.ai import recognise_reminders, recognise_rules
from tessellate.ai.recognise_windows import _WEEKDAY_CODES

_ORDER = ("FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "UNTIL")
#: A count past this is stepped no further: twenty years of weekdays.
_MOST = 5200


def _last_day(value: str, zone, as_written: bool) -> str:  # noqa: ANN001
    """UNTIL as a day where the event is: a `Z` moment is UTC, except this app's own, which is the day itself.
    "" for one past what can be reckoned: a series without an end."""
    if as_written or not value.endswith("Z"):
        return value[:8]
    moment = datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    try:
        return moment.astimezone(zone).strftime("%Y%m%d")
    except OverflowError:
        return ""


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


def _parts(rule: str) -> dict[str, str] | None:
    """A calendar's RRULE as its parts, or None for one that is no repeat."""
    parts = dict(item.split("=", 1) for item in rule.strip().upper().split(";") if "=" in item)
    #: An interval of nothing never moves on (it divided by zero); ValueError for one that is no number.
    return parts if "FREQ" in parts and int(parts.get("INTERVAL", 1)) >= 1 else None


def stored(rule: str, start: datetime, own: bool = False) -> str | None:
    """The `recurring` value for a calendar's RRULE, "none" for a series of one, or None when it cannot be kept.
    `start` is the first time, in the event's own zone."""
    if (parts := _parts(rule)) is None:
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


def _jump(parts: dict[str, str], at: datetime, turns: int, day: int) -> datetime:
    """`at` moved on whole turns in one step: days for daily and weekly, months for monthly and yearly. It lands
    where walking there would, on the anchor `day` where the month allows."""
    if turns <= 0:
        return at
    every = turns * int(parts.get("INTERVAL", 1))
    if months := {"MONTHLY": 1, "YEARLY": 12}.get(parts.get("FREQ", "")):
        return recognise_rules._add_months(at, every * months, parts, day)
    return at + timedelta(days=every * (7 if parts.get("FREQ") == "WEEKLY" else 1))


def _nth(rule: str, start: datetime, count: int) -> str:
    """The day of the last of `count` times, or "" for a series too long to have an end that matters."""
    if count > _MOST:
        return ""
    parts = recognise_rules._rule_parts(rule)
    #: Several weekdays make one turn of several times; all but the last turns are jumped, not walked.
    each = len(parts["BYDAY"].split(",")) if parts.get("FREQ") == "WEEKLY" and "BYDAY" in parts else 1
    turns = max(0, (count - 1) // each - 1)
    try:
        at = start
        for _ in range(count - 1 - turns * each):
            at = recognise_rules.next_occurrence(rule, at, start.day)
        return _jump(parts, at, turns, start.day).strftime("%Y%m%d")
    except (OverflowError, ValueError):  # past the last year there is
        return ""


def next_time(rule: str, start: datetime, now: datetime) -> datetime | None:
    """The series' first time at or after `now`, on its own clock, or None when it has ended. A series begun ten years
    ago lands on its next time, not ten years overdue."""
    if start >= now:
        return start
    parts = recognise_rules._rule_parts(rule)
    interval = int(parts.get("INTERVAL", 1))
    if months := {"MONTHLY": 1, "YEARLY": 12}.get(parts.get("FREQ", "")):
        behind, turn = (now.year - start.year) * 12 + now.month - start.month, months * interval
    else:
        behind, turn = (now - start).days, interval * (7 if parts.get("FREQ") == "WEEKLY" else 1)
    at = _jump(parts, start, behind // turn - 1, start.day)  # one turn short, then walked up to now
    while at < now:
        at = recognise_rules.next_occurrence(rule, at, start.day)
    return None if recognise_rules.past_end(rule, at.date()) else at


def past_cancelled(rule: str, at: datetime, day: int, cancelled: Callable[[datetime], bool], most: int) -> datetime | None:
    """`at`, or the first time after it the calendar did not cancel, or None when none is left. `most` is how many
    times were cancelled, so the walk is bounded."""
    for _ in range(most):
        if not cancelled(at):
            break
        if rule == "none":
            return None
        at = recognise_rules.next_occurrence(rule, at, day)
    return None if recognise_rules.past_end(rule, at.date()) else at


def in_their_days(rule: str, day: int, here: date, there: date) -> str | None:
    """A rule whose days are the event's (`here`), said in the reader's (`there`), which is where completing rolls it
    on; `day` is the series' day of the month. None when no shift says the same series."""
    shift = (there - here).days
    if not shift or rule == "none":
        return rule
    parts = recognise_rules._rule_parts(rule)
    if parts.get("FREQ") in ("MONTHLY", "YEARLY"):
        #: A day of the month moves with the zone only while neither side can fall off its month.
        same_month = here.month == there.month and max(day, here.day, there.day) <= 28
        if "BYDAY" in parts or "BYMONTHDAY" in parts or not same_month:
            return None
    if "BYDAY" in parts and not _shift_weekdays(parts, shift):
        return None
    if "UNTIL" in parts:
        _shift_until(parts, shift)
    return rule if "=" not in rule else ";".join(f"{key}={value}" for key, value in parts.items())


def _shift_weekdays(parts: dict[str, str], shift: int) -> bool:
    """BYDAY moved `shift` days. False when "every other week" would then pair different days: some crossed into
    the next week and some did not."""
    moved = [_WEEKDAY_CODES.index(code) + shift for code in parts["BYDAY"].split(",")]
    if parts.get("INTERVAL", "1") != "1" and len({index // 7 for index in moved}) > 1:
        return False
    parts["BYDAY"] = ",".join(_WEEKDAY_CODES[index] for index in sorted(index % 7 for index in moved))
    return True


def _shift_until(parts: dict[str, str], shift: int) -> None:
    try:
        parts["UNTIL"] = (datetime.strptime(parts["UNTIL"], "%Y%m%d") + timedelta(days=shift)).strftime("%Y%m%d")
    except OverflowError:
        del parts["UNTIL"]


def same_series(rule: str, one: datetime, other: datetime) -> bool:
    """Whether two times of one rule, read in one zone, are the same series: Monday's yoga is not Thursday's, though
    both are weekly, and the 08:00 pills are not the 20:00 ones."""
    if (one.hour, one.minute) != (other.hour, other.minute):
        return False
    parts = recognise_rules._rule_parts(rule)
    if "BYDAY" in parts or parts.get("FREQ") == "DAILY":
        return True
    if parts.get("FREQ") == "WEEKLY":
        return (one.date() - other.date()).days % 7 == 0
    days: tuple[date, date] = (one.date(), other.date())
    return days[0].day == days[1].day or min(d.day for d in days) >= 28
