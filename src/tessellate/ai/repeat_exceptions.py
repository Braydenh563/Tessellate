"""The days a repeat leaves out: months, public holidays, and the last or first working day (L-general-6351).

A stored rule says months as `BYMONTH` and a month's last weekday as `BYSETPOS`, both RFC 5545. Public holidays have
no RRULE part, so `HOLIDAYS=AU` or `HOLIDAYS=AU-TAS` is the app's own; the calendar file says them as dates
(`api/reminder_calendar`). Which country is never guessed: the saved region, else the browser's, else it is asked.
"""

from __future__ import annotations

import calendar
from datetime import date

from tessellate.ai.recognise_holidays import _calendar_of
from tessellate.ai.recognise_windows import _MONTHS, _WEEKDAY_CODES, home_region
from tessellate.core.calendar_words import localised_days
from tessellate.core.lazyre import lazy_compile
from tessellate.core.listing import listed

UNKNOWN = "?"
WHICH_COUNTRY = "Which country's public holidays? Say it with them, as in \u201cexcept bank holidays in Australia\u201d."
NO_MONTH = "That leaves out every month. Which months should it keep?"
_COUNTRIES = {
    "australia": "AU", "new zealand": "NZ", "england": "GB-ENG", "wales": "GB-WLS", "scotland": "GB-SCT",
    "northern ireland": "GB-NIR", "the uk": "GB", "uk": "GB", "ireland": "IE", "the us": "US", "usa": "US",
    "america": "US", "canada": "CA", "germany": "DE", "france": "FR", "india": "IN", "south africa": "ZA",
}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_NOT = r"(?:except|excluding|excl\.?|apart\sfrom|other\sthan|but\snot|not|bar|skipping|skip)\b\s(?:for\s|on\s|in\s|during\s|over\s|the\s)*"
_MONTH_LIST = rf"(?:{_MONTH})(?:(?:\s?,\s?(?:and\s)?|\s(?:and|or|nor)\s)(?:in\s)?(?:{_MONTH}))*(?![\w'\u2019]|\s\d)"
EXCEPT_MONTHS = lazy_compile(rf"\b{_NOT}(?P<months>{_MONTH_LIST})")
EXCEPT_HOLIDAYS = lazy_compile(
    rf"\b{_NOT}(?:bank|public)[\s-]holidays?(?:\s(?:in|for)\s(?P<country>{'|'.join(_COUNTRIES)}))?\b"
)
_ORDER = ("FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY", "BYMONTH", "BYSETPOS", "HOLIDAYS", "UNTIL")


def left_out(limit: str, locale: str | None = None) -> dict[str, str] | None:
    """The rule parts that leave out what these words name, or None when they name neither months nor holidays."""
    low = limit.lower()
    if found := EXCEPT_MONTHS.fullmatch(low):
        out = {_MONTHS[m] for m in lazy_compile(_MONTH).findall(found["months"])}
        return {"BYMONTH": ",".join(str(m) for m in range(1, 13) if m not in out)}
    if found := EXCEPT_HOLIDAYS.fullmatch(low):
        region = _COUNTRIES[found["country"]] if found["country"] else home_region(locale)
        return {"HOLIDAYS": region or UNKNOWN}
    return None


def with_parts(rule: str, extra: dict[str, str]) -> str:
    """`rule` with `extra` set, in the one order a stored rule is written in."""
    parts = dict(item.split("=", 1) for item in rule.split(";")) | extra
    return ";".join(f"{k}={parts[k]}" for k in _ORDER if k in parts)


def is_holiday(day: date, region: str) -> bool:
    country, _, subdiv = region.partition("-")
    book = _calendar_of(country, day.year, subdiv or None)
    return book is not None and day in book


def skipped(day: date, parts: dict) -> bool:
    """Whether the rule's months or holidays leave this day out."""
    months = parts.get("BYMONTH")
    if months and str(day.month) not in months.split(","):
        return True
    return "HOLIDAYS" in parts and is_holiday(day, parts["HOLIDAYS"])


def nth_of_those(year: int, month: int, parts: dict) -> date | None:
    """A month's `BYSETPOS`th day among its `BYDAY` weekdays that are not holidays ("the last working day")."""
    codes = parts["BYDAY"].split(",")
    days = [date(year, month, n) for n in range(1, calendar.monthrange(year, month)[1] + 1)]
    days = [d for d in days if _WEEKDAY_CODES[d.weekday()] in codes and not ("HOLIDAYS" in parts and is_holiday(d, parts["HOLIDAYS"]))]
    at = int(parts["BYSETPOS"])
    return days[at - 1 if at > 0 else at] if days else None


def month_words(parts: dict) -> str:
    """" except in August", or " in June and July only" when more are left out than kept."""
    if not (kept := [int(m) for m in parts.get("BYMONTH", "").split(",") if m]):
        return ""
    out = [m for m in range(1, 13) if m not in kept]
    named = [localised_days(date(2000, m, 1).strftime("%B")) for m in (out if len(out) <= len(kept) else kept)]
    return f" except in {listed(named)}" if len(out) <= len(kept) else f" in {listed(named)} only"


def except_words(parts: dict) -> str:
    return month_words(parts) + (" except public holidays" if "HOLIDAYS" in parts else "")


def working_day_words(parts: dict) -> str:
    which = "last" if parts["BYSETPOS"] == "-1" else "first"
    return f"every {which} {'working day' if 'HOLIDAYS' in parts else 'weekday'} of the month" + month_words(parts)
