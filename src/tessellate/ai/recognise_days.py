"""Days counted from another day, and clocks written the way people write them:
"a week on Friday", "Friday week", "three days before Christmas", "5.30pm"
(audits a1, b1 and b2, 2026-12-22: each was read as the near day or the near hour).

`recognise` adds these days to its own and reads `resolve`'s with them, so the
chips and the saved time agree. Nothing here imports it (`recognise_around`'s
split): the day a phrase counts from is read by `recognise_windows`.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone

from tessellate.ai.recognise_around import same_day_months_on
from tessellate.ai.recognise_units import UNITS
from tessellate.ai.recognise_windows import _MONTHS, _PARTS, _WEEKDAY_CODES, _amount, _month_end, _valid_day, find, span
from tessellate.core.calendar_words import ORDINALS, WEEKDAYS, WEEKDAY_ALT_LOWER, localised_days
from tessellate.core.lazyre import lazy_compile

_NAMES = WEEKDAY_ALT_LOWER + "|mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun"
_COUNT = r"\d{1,2}|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve"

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
#: "the monday after next". Said on a Tuesday the coming Monday is next week's, so it is the one after; "friday after
#: next" with a Friday still to come this week is one of two days, and asked (`which_after_next`).
_DAY_AFTER_NEXT = lazy_compile(rf"\b(?:on )?(?:the )?(?P<d>{_NAMES}|weekend) after next\b(?! (?:week|month|year|{_NAMES})\b)")
#: "the 1st of the month": one day, the next to come, its "of the month" with it.
_OF_THE_MONTH = lazy_compile(rf"\b(?:on )?(?:the )?(?P<d>last day|(?:\d{{1,2}}(?:st|nd|rd|th)|{'|'.join(ORDINALS)})(?: day)?) of the month\b")

#: "friday 8th" with no month said. A month right after it is the date reader's ("friday 8th jan").
_DAY_NUMBERED = lazy_compile(rf"\b(?P<d>{_NAMES}),? (?:the )?(?P<n>\d{{1,2}})(?:st|nd|rd|th)\b(?! (?:of|{'|'.join(_MONTHS)})\b)")
_WEEKDAY_ALONE = lazy_compile(rf"(?:on |this )?(?:{_NAMES})\.?")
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


def _numbered(low: str, today: date):  # noqa: ANN202
    """"Friday 8th" as the next 8th that is a Friday; one more than a year off is a slip, left as it was."""
    for found in _DAY_NUMBERED.finditer(low):
        weekday = _WEEKDAY_CODES.index(found["d"][:2].upper())
        for ahead in range(366):
            day = today + timedelta(days=ahead)
            if day.day == int(found["n"]) and day.weekday() == weekday:
                yield found.start(), found.end(), day, None
                break


def with_weekday(low: str, bases: list[tuple]) -> list[tuple]:
    """The days with the weekday said before one taken into it: "Friday 8 January" is one day, and next Friday was offered beside it."""
    alone = {base[1]: base for base in bases if _WEEKDAY_ALONE.fullmatch(low[base[0]:base[1]])}
    out, taken = [], set()
    for base in bases:
        gap = re.search(r",? (?:the )?$", low[max(0, base[0] - 6):base[0]])
        lead = alone.get(base[0] - len(gap.group())) if gap else None
        if lead and base[1] not in alone:
            taken.add(lead[:2])
            base = (lead[0], *base[1:])
        out.append(base)
    return [base for base in out if base[:2] not in taken]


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
    number = ORDINALS.get(word) or int(re.sub(r"\D", "", word))
    first = today.replace(day=1) if today.day <= number else _month_end(today) + timedelta(days=1)
    while _month_end(first).day < min(number, 31):
        first = _month_end(first) + timedelta(days=1)
    return first.replace(day=number)


def _in_two_weeks(found: re.Match, today: date) -> date | None:
    name = found["a"] or found["b"]
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=2)
    return monday + timedelta(days=_WEEKDAY_CODES.index(name[:2].upper())) if name else None


def _after_next(found: re.Match, today: date) -> tuple[date, bool]:
    """The first day "the monday after next" can be, and whether the week after's is as likely."""
    weekday = 5 if found["d"] == "weekend" else _WEEKDAY_CODES.index(found["d"][:2].upper())
    ahead = (weekday - today.weekday()) % 7 or 7
    return today + timedelta(days=ahead + 7), weekday > today.weekday()


def which_after_next(low: str, today: date) -> str:
    """The question "friday after next" leaves open while this week's Friday is still to come, else ""."""
    found = _DAY_AFTER_NEXT.search(low)
    first, open_ = _after_next(found, today) if found else (today, False)
    if not open_:
        return ""
    later = first + timedelta(days=7)
    return localised_days(f"Is that {WEEKDAYS[first.weekday()]} {first.day} {first:%B} or {WEEKDAYS[later.weekday()]} {later.day} {later:%B}?")


def counted_days(low: str, today: date, tense: str | None = None) -> list[Base]:
    """Every day `low` names by counting from another, longest reading of its words."""
    out = list(_from_a_day(low, today, tense or "future"))
    if tense == "past":
        return out
    out.extend(_numbered(low, today))
    for found in _DAY_WEEK.finditer(low):
        base = _day_at(low, found.start("d"), today, "future")
        if base:
            out.append((found.start(), found.end(), base[0] + timedelta(days=7), None))
    for found in _WEEK_AFTER_NEXT.finditer(low):
        day = _in_two_weeks(found, today)
        if day:
            out.append((found.start(), found.end(), day, None))
    out.extend((found.start(), found.end(), _after_next(found, today)[0], None) for found in _DAY_AFTER_NEXT.finditer(low))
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


def ahead(now: datetime, gap: timedelta) -> datetime:
    """`now` and so many hours or minutes on, as they pass: "in 3 hours" on the night the clocks change is three hours
    away, not three figures round the dial. Whole days keep the clock time."""
    if now.tzinfo is None or gap % timedelta(days=1) == timedelta(0):
        return now + gap
    return (now.astimezone(timezone.utc) + gap).astimezone(now.tzinfo)


def dotted_clocks(low: str) -> str:
    """"5.30pm" and "at 5.30" with the colon the clock readers look for: the same length, so offsets hold. A price
    or a measure ("at 5.30 each", "at 2.50") is left alone."""
    return _DOTTED.sub(lambda m: f"{m[1] or m[3]}:{m[2] or m[4]}", low) if "." in low else low


def said_half(digits: str, half: str | None) -> str | None:
    """"am", "pm", or None for a bare hour, whose half of the day is guessed. "24" for one written 24-hour, with its
    zero ("05:30"): five in the morning, unless the phrase says evening (audit a3, 2026-12-22)."""
    written = half is None and len(digits) == 2 and digits[0] == "0" and digits != "00"
    return "24" if written else (half or "").replace(".", "") or None


# --- clocks said aloud -------------------------------------------------------

_SPOKEN_HOURS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12,
}
_SPOKEN_MINUTES = {"half": 30, "quarter": 15, "five": 5, "ten": 10, "twenty": 20, "twenty-five": 25, "twenty five": 25}


#: "quarter past midnight" is in the night of the day it is said with, as midnight is (`recognise._midnight`).
_NAMED_HOURS = {"midnight": (24, None), "noon": (12, "pm"), "midday": (12, "pm")}


_HALF_LEAD = lazy_compile(r"(?:at|by|around|about) ")
_HALF_ENDS = lazy_compile(r"\s*(?:$|[,.;!?]|(?:on|today|tomorrow|tonight|this|next|in the|every|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b)")


def _by_named_hour(minutes: str | None, direction: str, said: str) -> tuple[int, int, str | None]:
    """"Quarter past midnight", "ten to noon"."""
    minute = _SPOKEN_MINUTES.get(minutes or "") or int(minutes or 0)
    hour, named = _NAMED_HOURS[said]
    return (hour, minute, named) if direction == "past" else (hour - 1, 60 - minute, "am" if hour == 12 else None)


def _half_is_clock(found: re.Match, said: str) -> bool:
    """"At half eight", "half eight tomorrow": a word on one side says it is a time."""
    return bool(_HALF_LEAD.match(found.group(0)) or (said != "one" and _HALF_ENDS.match(found.string, found.end())))


def _spoken_clock(found: re.Match) -> tuple[int, int, str | None] | None:
    """(hour, minute, "am"/"pm"/None) of "half past 4", "a quarter to five",
    "ten past 6pm": the clock as people say it aloud. "To" counts back from
    the next hour, so "quarter to 5" is 4:45. "Half eight" is 8:30, when a
    word before it or the end of the phrase after it says it is a time."""
    minutes, direction, half, said, meridiem = found.groups()
    if said in _NAMED_HOURS:
        return None if half else _by_named_hour(minutes, direction, said)
    if half and not (meridiem or _half_is_clock(found, said)):
        return None
    hour = int(said) if said.isdigit() else _SPOKEN_HOURS[said]
    if not 1 <= hour <= 12:
        return None
    minute = 30 if half else _SPOKEN_MINUTES.get(minutes) or int(minutes)
    if direction == "to":
        minute, hour = 60 - minute, 12 if hour == 1 else hour - 1
    return hour, minute, (meridiem or "").replace(".", "") or None


_WORD_MINUTES = {
    "fifteen": 15, "twenty": 20, "twenty-five": 25, "twenty five": 25, "thirty": 30, "thirty-five": 35,
    "thirty five": 35, "forty": 40, "forty-five": 45, "forty five": 45, "fifty": 50, "fifty-five": 55,
    "fifty five": 55,
}
#: Words after a bare word hour that make it a count, not a time ("at three
#: people"); "at one" alone is never read (it is "at one point" as often).
_NOT_A_CLOCK_NEXT = frozenset({"of", "more", "x", "people", "point", "time", "with", "another"})


def _word_clock(found: re.Match) -> tuple[int, int, str | None] | None:
    """(hour, minute, "am"/"pm"/None) of "3 o'clock", "at three", "at ten
    thirty", "at 1530", "at 15h30". The figure forms are 24-hour notation, so
    their hour is stated, never guessed: 1 to 11 is am, 12 is noon, 0 and
    13 to 23 stand as written. The word and o'clock forms keep the bare-hour
    rule (`_hour24`) unless they say am or pm."""
    got = found.groupdict()
    if got["o"] or got["w"]:
        said = got["o"] or got["w"]
        hour = int(said) if said.isdigit() else _SPOKEN_HOURS[said]
        meridiem = (got["wa"] or "").replace(".", "") or None
        return (hour, _WORD_MINUTES.get(got["wm"] or "", 0), meridiem) if 1 <= hour <= 12 else None
    hour, minute = int(got["hh"] or got["h2"]), int(got["mm"] or got["m2"])
    if hour > 23:
        return None
    return hour, minute, "am" if 1 <= hour <= 11 else "pm" if hour == 12 else None


def _word_clock_ok(low: str, found: re.Match) -> bool:
    """A bare word hour ("at three") is a time unless a count follows it
    ("at three people"), and never "one" ("at one point")."""
    got = found.groupdict()
    if not got["w"] or got["wm"] or got["wa"]:
        return True
    rest = low[found.end():].split()
    return got["w"] != "one" and not (rest and (rest[0].endswith("s") or rest[0] in UNITS or rest[0] in _NOT_A_CLOCK_NEXT))


def _hour24(hour: int, meridiem: str | None, evening: bool) -> int:
    if meridiem == "am":
        return 0 if hour == 12 else hour
    if meridiem == "pm":
        return hour if hour == 12 else hour + 12
    if hour > 12 or hour == 0:
        return hour
    if evening:
        return hour if hour == 12 else hour + 12
    return hour + 12 if 1 <= hour <= 6 and meridiem != "24" else hour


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


_BARE_NTH = lazy_compile(r"(?:on )?(?:the )?(?P<d>\d{1,2}(?:st|nd|rd|th))")


def monthly_day_again(words: str, now: date) -> date | None:
    """The next such day after today for "the 31st" or "last day of the month", else None (L-general-6558): said
    late on the day itself it is next month's, as "thursday" said on a Thursday is next week's."""
    low = words.lower().strip()
    found = _OF_THE_MONTH.match(low) or _BARE_NTH.match(low)
    #: A clock may follow ("the 31st at 6pm"); a month may not ("the 31st of march" is one day).
    if found and not re.match(r"(?: at |$)", low[found.end():]):
        found = None
    return _next_numbered(found["d"], now + timedelta(days=1)) if found else None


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


#: "3-5pm", "3 to 5pm", "between 8 and 10": a window of the clock, its end's am or pm lent to its start.
_ORDINARY = r"(?:chapters?|ch|pages?|pp?|sections?|questions?|q|exercises?|units?|weeks?|episodes?|ep|verses?|acts?|scenes?|levels?|steps?|parts?|items?|"\
    r"problems?|lessons?|rooms?|routes?|bus|train|flight|gate|bay|floor|numbers?|no|version|v|issue|ticket|task|form|table|page|kilometres?|km|size)"
_FIGURE = r"\d{1,2}(?::\d\d)?(?:\s?[ap]\.?m)?"


def window_opens(start: str, end: str, half: str | None) -> str | None:
    """The am or pm of a window's bare start: its end's, unless that would put the start after it ("11 to 1pm", "10-12pm")."""
    if not half or int(start) > 12:
        return None
    return half if int(start) % 12 < int(end) % 12 else {"a": "pm", "p": "am"}[half[0].lower()]


#: "at 3 or 4", "at 3-4", "at 10 to 4": two hours, or ten to four. An end with am or pm is a window, unless "to" could count back.
_TWO_HOURS = lazy_compile(
    rf"\b(?:at|by|around|about)\s(?P<said>{_FIGURE}\s?(?:(?:or|/|-|\u2013|to)\s?){_FIGURE})(?![\w:/])"
    rf"|(?<![\w.:/-])(?P<loose>{_FIGURE}\sor\s\d{{1,2}}(?::\d\d)?\s?[ap]m)\b"
)
_COUNTS_BACK = lazy_compile(r"(?:5|10|20|25)\sto\s\d")
#: A clock written so no reader takes it: an hour no day has, or figures that could as well be an amount or a year.
_NO_CLOCK = lazy_compile(r"(?<![\w.:/$\u00a3\u20ac-])(?:\d{1,2}:\d\d(?:\s?[ap]\.?m)?|\d{1,2}\s?[ap]\.?m)(?![\w:/%])")
_MAYBE_CLOCK = lazy_compile(
    r"(?<![\w.:/$\u00a3\u20ac-])(?:(?P<h>[01]?\d|2[0-3])\.(?P<m>[0-5]\d)|(?P<hh>[01]\d|2[0-3])(?P<mm>[0-5]\d)|(?P<h1>[1-9])(?P<m1>00|15|30|45)"
    r"|(?P<a>\d{1,2})\s?(?:-|\u2013|/|to|or)\s?\d{1,2})(?![\w:/%.]\d|[\w%])"
)
_COUNTED_NOUN = lazy_compile(rf"\b{_ORDINARY}\.?\s?#?(?:from\s|between\s)?\Z")


def _two_hours_said(low: str) -> str:
    for found in _TWO_HOURS.finditer(low):
        said = found["said"] or found["loose"]
        ends_named = re.search(r"[ap]\.?m$", said)
        if found["said"] and ends_named and "or" not in said and not _COUNTS_BACK.match(said):
            continue  # "at 3-5pm" is a window, for when it opens
        return said
    return ""


def _by_a_day(found: re.Match, low: str, left: str, days: list[tuple[int, int]]) -> bool:
    """Whether the figure touches a day that was read, on either side."""
    return any(
        not left[end:found.start()].strip(" ,") if found.start() >= end else not low[found.end():start].strip(" ,")
        for start, end in days
    )


def _may_be_clock(found: re.Match, low: str) -> bool:
    """Not "chapter 3-4", nor a pair no clock face has."""
    return not _COUNTED_NOUN.search(low[:found.start()]) and (not found["a"] or 1 <= int(found["a"]) <= 12)


def unread_clock(low: str, left: str, days: list[tuple[int, int]], clocked: bool) -> str:
    """What to ask of a clock no reader took, or took half of, else "". `left` is `low` with the words that were read
    blanked, `days` where a day was read and `clocked` whether a time was: a figure beside a day, with no time said,
    may be its clock ("17.45 friday", "1800 tomorrow"), and nine in the morning is never saved in its place."""
    if said := _two_hours_said(low):
        return f"\u201c{said}\u201d could be more than one time. Which one is it?"
    if clocked:
        return ""
    if found := _NO_CLOCK.search(left):
        return f"{found[0]} is not a time on the clock. What time should it remind you?"
    found = next((f for f in _MAYBE_CLOCK.finditer(left) if _by_a_day(f, low, left, days) and _may_be_clock(f, low)), None)
    if found is None:
        return ""
    if found["a"]:
        return f"\u201c{found[0]}\u201d could be more than one time. Which one is it?"
    hour, minute = found["h"] or found["hh"] or found["h1"], found["m"] or found["mm"] or found["m1"]
    return f"Is \u201c{found[0]}\u201d the time? Say \u201cat {hour}:{minute}\u201d, or give the time it should remind you."


def in_part(at: time, part: str | None, words: str) -> time:
    """A bare hour said with its part of the day: "at 5 this morning" is five, never seventeen."""
    if part == "morning" and 12 < at.hour < 19 and "pm" not in words and "p.m" not in words and not re.search(r"\b1[3-8]\b", words):
        return at.replace(hour=at.hour - 12)
    #: An hour before five said with the night is after midnight, not the afternoon (L-general-3271).
    if part in ("night", "tonight") and 0 < at.hour % 12 < 5 and not re.search(r"p\.?m\b|\b1[3-6]\b", words):
        return at.replace(hour=at.hour % 12)
    if part in ("afternoon", "evening", "night", "tonight") and at.hour < 12 and "am" not in words and "a.m" not in words:
        return at if at.hour == 0 else at.replace(hour=at.hour + 12)
    return at


_CLOCK_FIGURE = lazy_compile(r"(?<!\d)(?:0?[1-4]|12)(?!\d)|\b(?:one|two|three|four|twelve)\b")
_LATE_SAID = lazy_compile(r"(?<![\d:.])1[3-6](?!\d)|\bp\.?m\b|\d\s?pm\b")


def small_hours(at: datetime, part: str | None, words: str, day: date | None, now: datetime) -> datetime:
    """"Tonight at 1" is 1am after this evening, "Friday night at 12" the
    midnight that ends Friday, never one o'clock or noon gone by (L-general-3271)."""
    if part not in ("night", "tonight") or at.hour not in (0, 1, 2, 3, 4, 12, 13, 14, 15, 16) or _LATE_SAID.search(words):
        return at
    if not _CLOCK_FIGURE.search(words):
        return at
    early = datetime.combine(day or now.date(), time(at.hour % 12, at.minute), at.tzinfo)
    return early + timedelta(days=1) if early <= now or (day is not None and day != now.date()) else early


_PART_ALONE = lazy_compile(r"\b(?:in the (morning|afternoon|evening)|at (night))\b")


def parts_alone(low: str) -> list[tuple[int, int, str, time]]:
    """"check the starter in the morning": the part of the day as a reminder's time."""
    return [(m.start(), m.end(), m[1] or m[2], time(_PARTS[m[1] or m[2]])) for m in _PART_ALONE.finditer(low)]
