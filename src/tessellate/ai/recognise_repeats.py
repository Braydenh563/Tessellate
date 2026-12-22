"""How often a thing comes round, read and said back: "every Monday and
Thursday", "every day except Friday", "the 1st of every month" (audits b1, b2,
c1 and c2, 2026-12-22, where each of these lost half its days).

`recognise` asks `repeat_cands` for the recurrence spans of a text and lends it
its own clock reader, so nothing here imports it (the split `recognise_around`
has). A repeat is an RRULE as text; `rule_words` says one back, for the chips,
the chat's card and the Reminders list alike.
"""

from __future__ import annotations

import re
from datetime import time
from typing import Callable

from tessellate.ai.recognise_windows import _ORDINAL_N, _PARTS, _WEEKDAY_CODES, _amount
from tessellate.core.lazyre import lazy_compile
from tessellate.core.calendar_words import WEEKDAYS, WEEKDAY_ALT_LOWER

_SHORT = "mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun"
_NAMES = f"{WEEKDAY_ALT_LOWER}|{_SHORT}"
DAY_NAMES = {name[:2].upper(): name for name in WEEKDAYS}
_NTH_WORDS = {"-1": "last", "1": "first", "2": "second", "3": "third", "4": "fourth"}
_WEEKDAY_SET, _WEEKEND_SET = ("MO", "TU", "WE", "TH", "FR"), ("SA", "SU")
_ORDINAL_DAYS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}

#: A short name after a gap is a day only where a day can stand: "mon wed fri 6am",
#: never the "sun" of "every friday sun cream".
_DAY_ENDS = rf"(?=\s*(?:$|[,.;!?&/\d]|(?:and|at|by|from|until|till|starting|{_NAMES})\b))"
_ITEM = rf"(?:(?:{WEEKDAY_ALT_LOWER})s?|weekdays?|weekends?|(?:{_SHORT})\b)"
_NEXT_ITEM = rf"(?:(?:{WEEKDAY_ALT_LOWER})s?|weekdays?|weekends?|(?:{_SHORT})\b{_DAY_ENDS})"
_JOINT = r"(?:\s?,\s?(?:and\s)?|\s(?:and|plus)\s|\s?&\s?|/)(?:every\s|each\s|on\s)?"
_ITEMS = rf"{_ITEM}(?:{_JOINT}(?:{_ITEM})\b|\s{_NEXT_ITEM})"
_DAY_RANGE = rf"(?:{_NAMES})\s?(?:to|through|thru|till|until|-|–)\s?(?:{_NAMES})\b"
_COUNT = r"\d{1,2}|two|three|four|five|six"

#: What "every second" and "every third" count when no weekday is named: "every second day" is every other day.
_SPELL = r"(?:day|week|month|year|morning|afternoon|evening|night)\b"
_NTHS = {"third": 3, "3rd": 3, "fourth": 4, "4th": 4}

_SOURCES = {
    "every": (
        rf"\b(?:every|each)\s+((?:other|(?:second|2nd)(?=\s+{_SPELL}))\s+)?(?:({_COUNT}|(?:third|3rd|fourth|4th)(?=\s+{_SPELL}))\s+)?"
        rf"(day|week|month|year|fortnight|weekday|weekend|morning|afternoon|evening|night|{WEEKDAY_ALT_LOWER}|(?:{_SHORT}){_DAY_ENDS})s?\b"
        r"(?:\s+on\s+the\s+(\d{1,2})(?:st|nd|rd|th))?"
    ),
    "adverb": r"\b(daily|weekly|monthly|yearly|annually|fortnightly|nightly)\b",
    "once": r"\bonce\s(?:a|per|every|each)\s(day|week|fortnight|month|year)\b",
    #: "the last friday of the month", "every first monday": a weekday's place in its month (TIMELINE_PLAN 11 row 8).
    "nth_weekday": (
        r"\b(?:on\s)?(?:(every|each)\s+)?(?:the\s+)?(first|second|third|fourth|last|1st|2nd|3rd|4th)\s+("
        + WEEKDAY_ALT_LOWER + r")(\s+(?:of|in)\s+(?:the|every|each)\s+month)?\b"
    ),
    "second": rf"\b(?:every|each)\s(?:second|2nd)\s({WEEKDAY_ALT_LOWER})\b(?!\s(?:of|in)\s)",
    "plural_day": rf"\b(?:on\s)?((?:{WEEKDAY_ALT_LOWER})s|weekdays|weekends)\b",
    "days": (
        rf"\b(?P<lead>(?:(?:every|each)\s(?:(?P<other>other)\s|(?P<n>{_COUNT})\sweeks\son\s|week\son\s)?"
        rf"|weekly\son\s|(?:once|twice|(?:{_COUNT})\stimes)\s(?:a|per|every|each)\sweek\son\s)?)(?:on\s)?"
        rf"(?P<days>{_DAY_RANGE}|{_ITEMS}(?:{_JOINT}(?:{_ITEM})\b|\s{_NEXT_ITEM}){{0,6}})(?![\w-])"
    ),
    "except": (
        rf"\b(?:(?:every|each)\s(?P<of>day|weekday)|daily),?\s\(?(?:except|excluding|apart\sfrom|other\sthan|but\snot|but|bar|not)\s(?:for\s)?(?:on\s)?"
        rf"(?P<days>{_DAY_RANGE}|{_ITEM}(?:{_JOINT}(?:{_ITEM})\b|\s{_NEXT_ITEM}){{0,6}})(?![\w-])\)?"
    ),
    #: "the 1st of every month", "every 15th of the month", "monthly on the last day". The 31st and the last day are
    #: one rule: a shorter month's repeat lands on its last day (`recognise_reminders._add_months`).
    "month_day": (
        rf"\b(?:on\s)?(?P<every>every\s)?(?:the\s)?(?P<day>last\sday|(?:\d{{1,2}}(?:st|nd|rd|th)|{'|'.join(_ORDINAL_DAYS)})(?:\sday)?)"
        r"\s(?:of|in)\s(?P<each>every|each|the)\smonth\b"
        rf"|\b(?:(?:every|each)\smonth|monthly|once\sa\smonth)\son\sthe\s(?P<on>last\sday|\d{{1,2}}(?:st|nd|rd|th)|{'|'.join(_ORDINAL_DAYS)})\b(?!\s(?:{_NAMES}))"
    ),
    #: How often, in a shape no stored repeat has: asked, never saved as once.
    "unkept": (
        rf"\b(?:every|each)\s(?:(?:{_COUNT}|\d{{1,3}}|other|few|couple\sof|half|ten|fifteen|twenty|thirty)\s)?(?:an?\s)?(?:hours?|hrs?|minutes?|mins?)\b"
        r"|\bevery\sfew\s(?:days|weeks|months)\b"
        rf"|\b(?:twice|thrice|(?:{_COUNT}|a\sfew|several)\stimes)\s(?:a|an|per|every|each)\s(?:hour|day|week|fortnight|month|year)\b"
        r"|\btwice\s(?:daily|weekly|monthly)\b|\bhourly\b(?=\s*(?:$|[,.!?]|from\b|between\b|until\b|during\b))"
    ),
}
_COMPILED: dict[str, re.Pattern[str]] = {}
_SAYS_REPEAT = lazy_compile(r"\b(?:every|each|once|twice|times|daily|nightly|weekly|fortnightly|monthly|yearly|annually|month)\b|days\b|weekends\b")
#: What stands before a stretch of days that is one stretch, not a habit ("away from monday to friday").
_ONE_STRETCH = lazy_compile(r"\b(?:from|between)\s\Z")

#: The clock a repeat names right after its words, lent by `recognise`: (text, where, evening) to (time, characters used).
ClockAfter = Callable[[str, int, bool], tuple[time, int] | None]


def _rx(name: str) -> re.Pattern[str]:
    if name not in _COMPILED:
        _COMPILED[name] = re.compile(_SOURCES[name])
    return _COMPILED[name]


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _joined(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _days_words(codes: list[str], every: str) -> str:
    """The days of a weekly rule: "every weekday", "every day except Friday", "every Monday and Thursday"."""
    if len(codes) == 6 and every == "every":
        return f"every day except {next(name for code, name in DAY_NAMES.items() if code not in codes)}"
    whole = {_WEEKDAY_SET: "weekday", _WEEKEND_SET: "weekend"}.get(tuple(codes))
    return f"{every} {whole or _joined([DAY_NAMES[c] for c in codes])}"


def rule_words(rule: str) -> str:
    """"every 3 weeks", "every last Friday of the month", "every Monday and Thursday": a stored repeat said back."""
    if rule in ("daily", "weekly", "monthly"):
        return {"daily": "every day", "weekly": "every week", "monthly": "every month"}[rule]
    parts = dict(item.split("=", 1) for item in rule.split(";") if "=" in item)
    n = int(parts.get("INTERVAL", 1))
    every = "every other" if n == 2 else f"every {n}" if n > 1 else "every"
    codes = [c for c in parts.get("BYDAY", "").split(",") if c]
    if codes and codes[0] not in DAY_NAMES:
        return f"every {_NTH_WORDS.get(codes[0][:-2], codes[0][:-2])} {DAY_NAMES.get(codes[0][-2:], 'day')} of the month"
    if codes:
        return _days_words(codes, every)
    unit = {"DAILY": "day", "WEEKLY": "week", "MONTHLY": "month", "YEARLY": "year"}.get(parts.get("FREQ", ""), "time")
    words = f"{every} {unit}{'s' if n > 2 else ''}"
    day = int(parts.get("BYMONTHDAY", 0))
    return f"{words} on the {'last day' if day == 31 else _ordinal(day)}" if day else words


def says_repeat(words: str) -> bool:
    """Whether a recurrence span says it repeats ("every", "mondays"). "Mon wed fri" does not: most likely a habit, asked once."""
    return bool(_SAYS_REPEAT.search(words.lower()))


def weekly_question(rule: str) -> str:
    """What to ask of days named with no "every": "Repeat this every week, on Monday, Wednesday and Friday?"."""
    codes = rule.split("BYDAY=")[1].split(";")[0].split(",")
    return f"Repeat this every week, on {_joined([DAY_NAMES[c] for c in codes])}?"


def second_question(text: str) -> str:
    """What to ask of "every second tuesday", every two weeks to some and the month's second to others, else ""."""
    found = _rx("second").search(text.lower())
    if not found:
        return ""
    day = found[1].capitalize()
    return f"Is that every two weeks? Say \u201cevery other {day}\u201d, or \u201cthe second {day} of every month\u201d."


def unkept_repeat(text: str) -> tuple[int, int] | None:
    """Where the text says how often in a way no reminder can keep ("every 2 hours", "twice a day"), or None."""
    found = _rx("unkept").search(text.lower())
    return found.span() if found else None


def _codes_of(said: str) -> list[str]:
    """The weekday codes a list or a stretch of days names, in the week's order."""
    if re.fullmatch(_DAY_RANGE, said):
        first, last = (_WEEKDAY_CODES.index(re.split(r"[^a-z]", d)[0][:2].upper()) for d in re.findall(_NAMES, said))
        return [_WEEKDAY_CODES[i] for i in range(7) if (i - first) % 7 <= (last - first) % 7]
    named = set()
    for word in re.findall(rf"weekday|weekend|{_NAMES}", said):
        named |= {"weekday": set(_WEEKDAY_SET), "weekend": set(_WEEKEND_SET)}.get(word, {word[:2].upper()})
    return [c for c in _WEEKDAY_CODES if c in named]


def _weekly(codes: list[str], interval: int = 1) -> list[str]:
    if len(codes) == 7 and interval == 1:
        return ["FREQ=DAILY"]
    return ["FREQ=WEEKLY"] + ([f"INTERVAL={interval}"] if interval > 1 else []) + ["BYDAY=" + ",".join(codes)]


def _named_unit_rule(unit: str, interval: int) -> tuple[list[str], str] | None:
    """The rule and the unit's words for a weekday name, "weekday", "weekend"
    or a part of the day; None for a plain day, week, month or year."""
    if unit in ("weekday", "weekend"):
        return _weekly(list(_WEEKDAY_SET if unit == "weekday" else _WEEKEND_SET)), unit
    if unit in _PARTS:
        return ["FREQ=DAILY", f"BYHOUR={_PARTS[unit]}", "BYMINUTE=0"], unit
    code = unit[:2].upper()
    return (_weekly([code], interval), DAY_NAMES[code]) if re.fullmatch(_NAMES, unit) else None


def _every_rule(other: str | None, count: str | None, unit: str, monthday: str | None) -> tuple[list[str], str]:
    """The rule and the words for one "every ..." match."""
    count = str(_NTHS.get(count, count)) if count else None
    interval = 2 if other else (_amount(count) if count else None) or 1
    words = "every " + ("other " if other else f"{count} " if count else "")
    named = _named_unit_rule(unit, interval)
    if named is not None:
        return named[0], words + named[1]
    freq = {"day": "DAILY", "week": "WEEKLY", "fortnight": "WEEKLY", "month": "MONTHLY", "year": "YEARLY"}[unit]
    interval *= 2 if unit == "fortnight" else 1
    rule = [f"FREQ={freq}"] + ([f"INTERVAL={interval}"] if interval > 1 else [])
    if monthday:
        rule.append(f"BYMONTHDAY={int(monthday)}")
    return rule, words + unit + ("s" if interval > 1 and not other else "")


def _adverb_rule(adverb: str) -> list[str]:
    """The rule for "daily", "nightly", "weekly", "fortnightly", "monthly", "yearly", "annually"."""
    freq = {"daily": "DAILY", "nightly": "DAILY", "weekly": "WEEKLY", "fortnightly": "WEEKLY", "monthly": "MONTHLY",
            "yearly": "YEARLY", "annually": "YEARLY"}[adverb]
    rule = [f"FREQ={freq}"] + (["INTERVAL=2"] if adverb == "fortnightly" else [])
    return rule + (["BYHOUR=20", "BYMINUTE=0"] if adverb == "nightly" else [])


def _days_rules(low: str, bare: bool):  # noqa: ANN202
    """(match, rule) for "every Monday and Thursday" and "every day except Friday". A list with no "every" ("mon wed
    fri", "monday to friday") counts only when `bare`: a reminder's own words, where it is shown and asked."""
    for found in _rx("days").finditer(low):
        if not says_repeat(found.group(0)) and (not bare or _ONE_STRETCH.search(low[:found.start()])):
            continue
        interval = 2 if found["other"] else (_amount(found["n"]) if found["n"] else None) or 1
        yield found, _weekly(_codes_of(found["days"]), interval)
    for found in _rx("except").finditer(low):
        out = _codes_of(found["days"])
        left = [c for c in (_WEEKDAY_SET if found["of"] == "weekday" else _WEEKDAY_CODES) if c not in out]
        if left:
            yield found, _weekly(left)


def _month_rules(low: str):  # noqa: ANN202
    """(match, rule) for a day of every month, by its number, its place or its weekday. "The 1st of the month" and
    "last friday" alone are one day, not a repeat: an "every" has to be said, or for a weekday, the month."""
    for found in _rx("month_day").finditer(low):
        if found["each"] == "the" and not found["every"]:
            continue
        said = (found["day"] or found["on"]).split(" ")[0]
        day = 31 if said == "last" else _ORDINAL_DAYS.get(said) or int(re.sub(r"\D", "", said))
        if 1 <= day <= 31:
            yield found, ["FREQ=MONTHLY", f"BYMONTHDAY={day}"]
    for found in _rx("nth_weekday").finditer(low):
        every, nth, name, month = found.groups()
        if every or month:
            yield found, ["FREQ=MONTHLY", f"BYDAY={_ORDINAL_N[nth]}{name[:2].upper()}"]


def _named_repeats(low: str, bare: bool):  # noqa: ANN202
    """(match, rule, words) for every way a repeat is said."""
    every = [(found, *_every_rule(*found.groups())) for found in _rx("every").finditer(low)]
    yield from every
    #: "weekly review every friday": with an "every ..." said, "weekly" is the thing's name, not a second repeat (Brief 66's sweep).
    for found in () if every else _rx("adverb").finditer(low):
        yield found, _adverb_rule(found.group(1)), found.group(1)
    for found in _rx("once").finditer(low):
        yield found, *_every_rule(None, None, found.group(1), None)
    for found in _rx("plural_day").finditer(low):
        yield found, _weekly(_codes_of(found.group(1))), "every " + found.group(1)[:-1]
    for found, rule in (*_days_rules(low, bare), *_month_rules(low)):
        yield found, rule, rule_words(";".join(rule))


def repeat_cands(low: str, clock_after: ClockAfter, bare: bool = False) -> list[tuple]:
    """Every recurrence `low` says, as `recognise`'s candidates, each with the clock said right after it."""
    out = []
    for found, rule, words in _named_repeats(low, bare):
        end, evening = found.end(), any(r in ("BYHOUR=18", "BYHOUR=20") for r in rule)
        clock = clock_after(low, end, evening)
        if clock is not None:
            at, used = clock
            rule = [r for r in rule if not r.startswith(("BYHOUR", "BYMINUTE"))] + [f"BYHOUR={at.hour}", f"BYMINUTE={at.minute}"]
            end += used
            words += f" at {at:%H:%M}"
        out.append((found.start(), end, "recurrence", ";".join(rule), words, 0))
    return out
