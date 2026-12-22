"""Days counted from another day, and clocks written the way people write them:
"a week on Friday", "Friday week", "three days before Christmas", "5.30pm"
(audits a1, b1 and b2, 2026-12-22: each was read as the near day or the near hour).

`recognise` adds these days to its own and reads `resolve`'s with them, so the
chips and the saved time agree. Nothing here imports it (`recognise_around`'s
split): the day a phrase counts from is read by `recognise_windows`.
"""

from __future__ import annotations

import re
from datetime import date, time, timedelta

from tessellate.ai.recognise_around import same_day_months_on
from tessellate.ai.recognise_windows import _MONTHS, _PARTS, _WEEKDAY_CODES, _amount, _month_end, _valid_day, find, span
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER
from tessellate.core.lazyre import lazy_compile

_NAMES = WEEKDAY_ALT_LOWER + "|mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun"
_COUNT = r"\d{1,2}|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve"
_ORDINAL_DAYS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}

#: "a week on friday", "two weeks from friday", "a week tomorrow". Never after "in" ("in a week on friday" is that
#: week's Friday, `recognise._weeks_on_day`), "for" (how long), or a word of how often ("once a week on friday").
_WEEKS_FROM = lazy_compile(
    rf"(?<!\bin )(?<!\bfor )(?<!\bonce )(?<!\btwice )(?<!\btimes )(?<!\bevery )(?<![\w-])(?P<n>{_COUNT}) (?P<u>weeks?|fortnights?) "
    rf"(?=(?:on|from) (?:{_NAMES}|tomorrow|today)\b|tomorrow\b|today\b)(?:on |from )?"
)
#: "friday week": the Friday after the one to come. "Friday week 3" and "monday week planning" are a week's name.
_DAY_WEEK = lazy_compile(
    rf"(?<!\bevery )(?<!\bthis )(?<!\blast )\b(?P<d>{_NAMES}|tomorrow|today) week\b"
    r"(?=\s*(?:$|[,.;:!?]|(?:at|by|around|to|about|with|for|and|in|from|morning|afternoon|evening|night)\b|\d{1,2}(?::\d|\s?[ap]m)))"
)
#: "three days before christmas", "the night before the 3rd". After "alert me" it is an early alert, not the day.
_COUNTED = lazy_compile(
    rf"(?<!\balert )(?<!\balert me )(?<!\bwarn me )(?<!\bnotify me )(?<!\bping me )(?<![\w-])"
    rf"(?:(?P<n>{_COUNT}|the) (?P<u>days?|weeks?|fortnights?|months?|evening|night)|day(?= after tomorrow)) (?P<w>before|after) "
)
_WEEK_AFTER_NEXT = lazy_compile(rf"\b(?:(?:on )?(?P<a>{_NAMES}) )?(?:in )?(?:the )?week after next(?:,? (?:on )?(?P<b>{_NAMES}))?\b")
#: "the 1st of the month": one day, the next to come, its "of the month" with it.
_OF_THE_MONTH = lazy_compile(rf"\b(?:on )?(?:the )?(?P<d>last day|(?:\d{{1,2}}(?:st|nd|rd|th)|{'|'.join(_ORDINAL_DAYS)})(?: day)?) of the month\b")

#: (start, end, the day, the part of it said).
Base = tuple[int, int, date, "str | None"]


def _day_at(low: str, at: int, today: date, tense: str) -> tuple[date, int] | None:
    """The one day named right at `at`, and where its words end."""
    for lead in ("", "the ", "on "):
        if not low.startswith(lead, at):
            continue
        found = next(iter(find(low[at + len(lead):])), None)
        got = span(found[2], today, tense) if found and found[0] == 0 else None
        if got and got[0] == got[1]:
            return got[0], at + len(lead) + found[1]
    return None


def _moved(day: date, amount: int, unit: str) -> date:
    if unit.startswith("month"):
        return same_day_months_on(day, amount)
    return day + timedelta(days=amount * {"w": 7, "f": 14}.get(unit[0], 1))


def _from_a_day(low: str, today: date, tense: str):  # noqa: ANN202
    """The days counted off a day named after them."""
    for pattern in (_WEEKS_FROM, _COUNTED):
        for found in pattern.finditer(low):
            got = found.groupdict()
            unit = got["u"] or "day"
            if got["n"] == "the" and unit not in ("day", "night", "evening"):
                continue  # "the week before christmas" is a week, `recognise_around`'s
            base = _day_at(low, found.end(), today, tense)
            if base is None:
                continue
            amount = _amount(got["n"]) if got["n"] and got["n"] != "the" else 1
            part = unit if unit in ("night", "evening") else None
            yield found.start(), base[1], _moved(base[0], -(amount or 1) if got.get("w") == "before" else amount or 1, unit), part


def _next_numbered(said: str, today: date) -> date:
    """The next day with this number, or the month's last."""
    if said.startswith("last"):
        return _month_end(today)
    word = said.split(" ")[0]
    number = _ORDINAL_DAYS.get(word) or int(re.sub(r"\D", "", word))
    first = today.replace(day=1) if today.day <= number else _month_end(today) + timedelta(days=1)
    while _month_end(first).day < min(number, 31):
        first = _month_end(first) + timedelta(days=1)
    return first.replace(day=number)


def _in_two_weeks(found: re.Match, today: date) -> date | None:
    name = found["a"] or found["b"]
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=2)
    return monday + timedelta(days=_WEEKDAY_CODES.index(name[:2].upper())) if name else None


def counted_days(low: str, today: date, tense: str | None = None) -> list[Base]:
    """Every day `low` names by counting from another, longest reading of its words."""
    out = list(_from_a_day(low, today, tense or "future"))
    if tense == "past":
        return out
    for found in _DAY_WEEK.finditer(low):
        base = _day_at(low, found.start("d"), today, "future")
        if base:
            out.append((found.start(), found.end(), base[0] + timedelta(days=7), None))
    for found in _WEEK_AFTER_NEXT.finditer(low):
        day = _in_two_weeks(found, today)
        if day:
            out.append((found.start(), found.end(), day, None))
    out.extend(
        (found.start(), found.end(), _next_numbered(found["d"], today), None)
        for found in _OF_THE_MONTH.finditer(low) if 1 <= int(re.sub(r"\D", "", found["d"]) or 1) <= 31
    )
    return out


# --- clocks as written -------------------------------------------------------

_DOTTED = lazy_compile(
    r"(?<![\d.,£$€])(\d{1,2})\.([0-5]\d)(?=\s?(?:am|pm|a\.m|p\.m)\b)"
    r"|(?<=\bat )(\d{1,2})\.(00|15|30|45)(?![\d%/°]|\.\d|\s?(?:each|per|an?|[a-z]{1,3}/|k|kg|g|lbs?|oz|km|m|cm|mm|ml|l|mph|kph|degrees?|percent|pounds?|dollars?|euros?|quid)\b)"
)


def dotted_clocks(low: str) -> str:
    """"5.30pm" and "at 5.30" with the colon the clock readers look for: the same length, so offsets hold. A price
    or a measure ("at 5.30 each", "at 2.50") is left alone."""
    return _DOTTED.sub(lambda m: f"{m[1] or m[3]}:{m[2] or m[4]}", low) if "." in low else low


def said_half(digits: str, half: str | None) -> str | None:
    """"am", "pm", or None for a bare hour, whose half of the day is guessed. "24" for one written 24-hour, with its
    zero ("05:30"): five in the morning, unless the phrase says evening (audit a3, 2026-12-22)."""
    written = half is None and len(digits) == 2 and digits[0] == "0" and digits != "00"
    return "24" if written else (half or "").replace(".", "") or None


# --- a day no calendar has ---------------------------------------------------

_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_LEAD = r"\b(?:(?:on|by|for) )?(?:the )?"
_DAY_AND_MONTH = lazy_compile(
    rf"{_LEAD}(?:(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<m1>{_MONTH})|(?P<m2>{_MONTH}) (?P<d2>\d{{1,2}})(?:st|nd|rd|th)?)\b(?![\d:])(?:,? (?P<y>(?:19|20)\d\d)\b)?"
)
_DATE_IN_FIGURES = lazy_compile(rf"{_LEAD}(?:(?P<y>\d{{4}})-(?P<m>\d\d)-(?P<d>\d\d)|(?P<a>\d{{1,2}})/(?P<b>\d{{1,2}})(?:/(?P<z>\d{{4}}|\d\d))?)(?![\d/])")


def _said_date(found: re.Match) -> tuple[int, int, int | None] | None:
    """(day, month, year or None) of a `_DAY_AND_MONTH` match; None for a count ("in may 40 roses")."""
    year = found["y"]
    if int(found["d1"] or found["d2"]) > (39 if found["d1"] else 31):
        return None
    return int(found["d1"] or found["d2"]), _MONTHS[found["m1"] or found["m2"]], int(year) if year else None


def _figures_date(found: re.Match) -> tuple[int, int, int | None] | None:
    """The same of a `_DATE_IN_FIGURES` match; None for a pair that is a date one way round, or a fraction ("50/50")."""
    if found["y"]:
        return int(found["d"]), int(found["m"]), int(found["y"])
    month, day = sorted((int(found["a"]), int(found["b"])))
    year = int(found["z"]) + (2000 if len(found["z"]) == 2 else 0) if found["z"] else None
    return (day, month, year) if 1 <= month <= 12 and 28 < day <= 31 else None


def no_such_day(low: str, today: date) -> tuple[int, int, str] | None:
    """(start, end, the day named back) of a day no calendar has: "31 February", "31/04", "29 February" when neither
    this year nor the next has one (audit a2, 2026-12-22: the clock beside it was saved for today)."""
    for reader, pattern in ((_said_date, _DAY_AND_MONTH), (_figures_date, _DATE_IN_FIGURES)):
        for found in pattern.finditer(low):
            said = reader(found)
            years = (said[2],) if said and said[2] else (today.year, today.year + 1)
            if said and not (1 <= said[1] <= 12 and any(_valid_day(year, said[1], said[0]) for year in years)):
                name = next(name for name, number in _MONTHS.items() if number == said[1]).capitalize() if 1 <= said[1] <= 12 else ""
                year = f" in {said[2] or today.year + 1}" if (said[0], said[1]) == (29, 2) else ""
                return found.start(), found.end(), f"{said[0]} {name}{year}" if name else found.group(0).split()[-1]
    return None


def in_part(at: time, part: str | None, words: str) -> time:
    """A bare hour said with its part of the day: "at 5 this morning" is five, never seventeen."""
    if part == "morning" and 12 < at.hour < 19 and "pm" not in words and "p.m" not in words and not re.search(r"\b1[3-8]\b", words):
        return at.replace(hour=at.hour - 12)
    if part in ("afternoon", "evening", "night", "tonight") and at.hour < 12 and "am" not in words and "a.m" not in words:
        return at if at.hour == 0 else at.replace(hour=at.hour + 12)
    return at


_PART_ALONE = lazy_compile(r"\b(?:in the (morning|afternoon|evening)|at (night))\b")


def parts_alone(low: str) -> list[tuple[int, int, str, time]]:
    """"check the starter in the morning": the part of the day as a reminder's time."""
    return [(m.start(), m.end(), m[1] or m[2], time(_PARTS[m[1] or m[2]])) for m in _PART_ALONE.finditer(low)]
