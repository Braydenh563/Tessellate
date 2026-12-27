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
from datetime import date, time
from typing import Callable

from tessellate.ai.repeat_exceptions import EXCEPT_DATES, EXCEPT_HOLIDAYS, EXCEPT_MONTHS, UNKNOWN, except_words, real_parts, working_day_words
from tessellate.ai.recognise_windows import _MONTHS, _ORDINAL_N, _PARTS, _WEEKDAY_CODES, HOLIDAY_NAMES, _amount, home_region, _season_first_months
from tessellate.core.listing import listed
from tessellate.core.lazyre import lazy_compile
from tessellate.core.calendar_words import ORDINALS, WEEKDAYS, WEEKDAY_ALT_LOWER, localised_days

_SHORT = "mon|tues|tue|weds|wed|thurs|thur|thu|fri|sat|sun"
_NAMES = f"{WEEKDAY_ALT_LOWER}|{_SHORT}"
#: "Monthly on the fifteenth floor", "the eleventh hour": a place in a row, no day of the month.
_OF_A_PLACE = r"(?:floor|storey|level|hour|page|street|avenue|row|hole|lap|try|attempt|time|century|birthday|anniversary)\b"
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_MONTH_BEFORE = lazy_compile(rf"\b(?:{_MONTH})\s\Z")
DAY_NAMES = {name[:2].upper(): name for name in WEEKDAYS}
_NTH_WORDS = {"-1": "last", "1": "first", "2": "second", "3": "third", "4": "fourth"}
_WEEKDAY_SET, _WEEKEND_SET = ("MO", "TU", "WE", "TH", "FR"), ("SA", "SU")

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
_SPELL = r"(?:day|week|month|quarter|year|morning|afternoon|evening|night)\b"
_NTHS = {"third": 3, "3rd": 3, "fourth": 4, "4th": 4}

_SOURCES = {
    "every": (
        rf"\b(?:every|each)\s+((?:other|(?:second|2nd)(?=\s+{_SPELL}))\s+)?(?:({_COUNT}|(?:third|3rd|fourth|4th)(?=\s+{_SPELL}))\s+)?"
        rf"(day|week|month|quarter|year|fortnight|weekday|weekend|morning|afternoon|evening|night|{WEEKDAY_ALT_LOWER}|(?:{_SHORT}){_DAY_ENDS})s?\b"
        r"(?:\s+on\s+the\s+(\d{1,2})(?:st|nd|rd|th))?"
    ),
    "adverb": r"\b(daily|weekly|monthly|quarterly|yearly|annually|fortnightly|nightly)\b",
    "once": r"\bonce\s(?:a|per|every|each)\s(day|week|fortnight|month|quarter|year)\b",
    #: "the last friday of the month", "every first monday": a weekday's place in its month (TIMELINE_PLAN 11 row 8).
    "nth_weekday": (
        r"\b(?:on\s)?(?:(every|each)\s+)?(?:the\s+)?(first|second|third|fourth|last|1st|2nd|3rd|4th)\s+("
        + WEEKDAY_ALT_LOWER + r")(\s+(?:of|in)\s+(?:the|every|each)\s+month)?\b"
    ),
    #: "the last working day of the month", "monthly on the first weekday" (L-general-6351).
    "working_day": (
        r"\b(?P<every>(?:monthly|(?:every|each)\s+month),?\s+)?(?:on\s+)?(?:the\s+)?(?:(?P<each>every|each)\s+)?(?P<at>first|last)\s+(?P<kind>working|business|week)[\s-]?day"
        r"(?P<month>\s+(?:of|in)\s+(?:the|every|each)\s+month)?\b"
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
        rf"\b(?:on\s)?(?P<every>every\s)?(?:the\s)?(?P<day>last\sday|(?:\d{{1,2}}(?:st|nd|rd|th)|{'|'.join(ORDINALS)})(?:\sday)?)"
        r"\s(?:of|in)\s(?P<each>every|each|the)\smonth\b"
        rf"|\b(?:(?:every|each)\smonth|monthly|once\sa\smonth)\son\sthe\s(?P<on>last\sday|\d{{1,2}}(?:st|nd|rd|th)|{'|'.join(ORDINALS)})\b(?!\s(?:{_NAMES}|{_OF_A_PLACE}))"
        r"|\b(?:(?:at|on|by)\s)?(?:the\s)?(?P<end>end\sof\s(?:every|each)\smonth|(?:every|each)\smonth[\s-]end)\b"
    ),
    #: "31st monthly", "monthly pay card on 31st": the day of a monthly repeat, wherever in a reminder's words it is said.
    "monthly": r"\b(?:(?:every|each)\s(?:single\s)?month|once\s(?:a|every|each)\smonth|monthly)\b(?!\s(?:of|on\sthe)\b)",
    "its_day": (
        r"(?<!\bmay\s)(?<!\w\sfrom\s)\b(?:on\s)?(?:the\s)?(?P<day>\d{1,2})(?:st|nd|rd|th)\b(?=\s*(?:$|[,.;:!?&]|\d|(?:at|by|around|about|and|or|to|in|every|each|monthly|once|for|until|till|from|starting|noon|midday|midnight)\b))"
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
_SAYS_REPEAT = lazy_compile(r"\b(?:every|each|once|twice|times|daily|nightly|weekly|fortnightly|monthly|quarterly|yearly|annually|month|quarter)\b|days\b|weekends\b")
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


def _days_words(codes: list[str], every: str) -> str:
    """The days of a weekly rule: "every weekday", "every day except Friday", "every Monday and Thursday"."""
    if len(codes) == 6 and every == "every":
        return f"every day except {next(name for code, name in DAY_NAMES.items() if code not in codes)}"
    whole = {_WEEKDAY_SET: "weekday", _WEEKEND_SET: "weekend"}.get(tuple(codes))
    return f"{every} {whole or listed([DAY_NAMES[c] for c in codes])}"


def _narrowed_words(parts: dict) -> str:
    """A repeat with days left out, or counted in working days, said back."""
    if "BYSETPOS" in parts:
        return working_day_words(parts)
    plain = ";".join(f"{k}={v}" for k, v in parts.items() if k not in ("BYMONTH", "HOLIDAYS", "NOTON"))
    return rule_words(plain) + except_words(parts)


def _byday_words(codes: list[str], every: str) -> str:
    """The days a rule names: "every last Friday of the month", "every Monday and Thursday"."""
    if codes[0] not in DAY_NAMES:
        return f"every {_NTH_WORDS.get(codes[0][:-2], codes[0][:-2])} {DAY_NAMES.get(codes[0][-2:], 'day')} of the month"
    return _days_words(codes, every)


#: The three repeats stored as one word.
_PLAIN_WORDS = {"daily": "every day", "weekly": "every week", "monthly": "every month"}


def _unit_words(parts: dict, every: str, n: int) -> str:
    """A repeat with no days named: "every 3 weeks", "every month on the last day"."""
    unit = {"DAILY": "day", "WEEKLY": "week", "MONTHLY": "month", "YEARLY": "year"}.get(parts.get("FREQ", ""), "time")
    words = f"{every} {unit}{'s' if n > 2 else ''}"
    day = int(parts.get("BYMONTHDAY", 0))
    return f"{words} on the {'last day' if day == 31 else _ordinal(day)}" if day else words


def rule_words(rule: str) -> str:
    """"every 3 weeks", "every last Friday of the month", "every Monday and Thursday": a stored repeat said back."""
    rule = real_parts(rule)
    if ";UNTIL=" in rule:
        head, last = rule.split(";UNTIL=")
        day = date(int(last[:4]), int(last[4:6]), int(last[6:8]))
        return f"{rule_words(head)} until {localised_days(f'{day.day} {day:%B %Y}')}"
    if plain := _PLAIN_WORDS.get(rule):
        return plain
    parts = dict(item.split("=", 1) for item in rule.split(";") if "=" in item)
    n = int(parts.get("INTERVAL", 1))
    every = "every other" if n == 2 else f"every {n}" if n > 1 else "every"
    if parts.keys() & {"BYSETPOS", "BYMONTH", "HOLIDAYS", "NOTON"}:
        return _narrowed_words(parts)
    codes = [c for c in parts.get("BYDAY", "").split(",") if c]
    if codes:
        return _byday_words(codes, every)
    return _unit_words(parts, every, n)


def turn_words(recurring: str, due: date) -> str:
    """A stored repeat first due on `due`, said with its day: "every Tuesday", "every month on the 1st"; "" for one that does not repeat."""
    if not recurring or recurring == "none":
        return ""
    if recurring == "weekly":
        return f"every {due:%A}"
    if recurring == "monthly":
        return f"every month on the {due.day}{'th' if 10 < due.day < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(due.day % 10, 'th')}"
    return "every day" if recurring == "daily" else rule_words(recurring)


def says_repeat(words: str) -> bool:
    """Whether a recurrence span says it repeats ("every", "mondays"). "Mon wed fri" does not: most likely a habit, asked once."""
    return bool(_SAYS_REPEAT.search(words.lower()))


def weekly_question(rule: str) -> str:
    """What to ask of days named with no "every": "Repeat this every week, on Monday, Wednesday and Friday?"."""
    codes = rule.split("BYDAY=")[1].split(";")[0].split(",")
    return f"Repeat this every week, on {listed([DAY_NAMES[c] for c in codes])}?"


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


_DAY_SAID = (
    rf"(?:the\s)?(?:(?:start|end|middle|beginning)\sof\s(?:the\s)?)?(?:\d{{1,2}}(?:st|nd|rd|th)?\s(?:of\s)?(?:{_MONTH})|(?:{_MONTH})(?:\s\d{{1,2}}(?:st|nd|rd|th)?)?"
    rf"|\d{{1,2}}(?:st|nd|rd|th)|\d{{4}}-\d\d-\d\d|\d{{1,2}}/\d{{1,2}}(?:/\d+)?|(?:19|20)\d\d|(?:{_NAMES})s?|{HOLIDAY_NAMES}"
    r"|(?:(?:bank|public|school|half)[\s-])?(?:holidays?|terms?)(?:[\s-]time)?|tomorrow|(?:next|this)\s\w+|(?:spring|summer|autumn|winter|year|month|week)\b)(?:\sday)?(?:\s(?:19|20)\d\d)?(?!\w)"
)
_LONG = {"day": 1, "night": 1, "week": 7, "fortnight": 14, "month": 30, "term": 90, "year": 365}
#: Words that end a repeat or leave some of its days out. No stored rule says them, so they are asked, never dropped.
_LIMITS = (
    lazy_compile(rf"\b(?:up\s)?(?:until|till|til|through|ending|ends|stopping|before)\s(?:on\s|in\s)?{_DAY_SAID}"),
    lazy_compile(rf"(?:\bfrom\b[^.;]{{1,40}}?\s)(?P<said>(?:to|-)\s{_DAY_SAID})"),
    lazy_compile(
        rf"\b(?:except|excluding|excl\.?|apart\sfrom|other\sthan|but\snot|not|bar|skipping|skip|unless\sit(?:'s|\sis)|only)\s(?:for\s|on\s|in\s|during\s|over\s|the\s)*{_DAY_SAID}"
    ),
    lazy_compile(rf"\b(?:in|during)\s(?:the\s)?(?:{_MONTH}|(?:term|school|half)[\s-](?:time|terms?|holidays?)|spring|summer|autumn|winter)\b"),
    lazy_compile(r"\b(?:last|first|second|third|1st|2nd|3rd)\s(?:working|business|week)\s?day\b"),
)
_FOR_SO_LONG = lazy_compile(
    r"\bfor\s(?:the\s)?(?:(?:next|coming|first|rest\sof\sthe)\s)?(?:(?P<n>\d{1,3}|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve|a\scouple\sof|a\sfew|several)\s)?"
    r"(?P<u>day|night|week|fortnight|month|term|year)s?\b"
)
_SO_MANY = lazy_compile(r"^,?\s(?:for\s)?(?:(?:\d{1,3}|two|three|four|five|six|seven|eight|nine|ten|twelve)\s(?:times|sessions|occurrences|goes)|x\s?\d{1,3}|\d{1,3}x)\b(?!\s(?:a|per|each|every)\b)")


#: One of these is in any words that leave days out: without it the two patterns are not run.
_LEAVING = ("except", "excl", "apart", "other", "not", "bar", "skip")


def _days_left_out(low: str, repeat: tuple[int, int]) -> re.Match | None:
    """"not in august" or "except bank holidays", said outside the repeat's own words."""
    if not any(word in low for word in _LEAVING):
        return None
    for pattern in (EXCEPT_DATES, EXCEPT_MONTHS, EXCEPT_HOLIDAYS):
        if (found := pattern.search(low)) and (found.end() <= repeat[0] or found.start() >= repeat[1]):
            return found
    return None


def limit_said(text: str, repeat: tuple[int, int], rule: str) -> str:
    """The words that end a repeat or leave some of its days out ("until march", "for 4 weeks", "except bank holidays"),
    or "". `repeat` is where the repeat itself is said: "every day except friday" is a rule, not a limit on one."""
    low = text.lower()
    yearly = "YEARLY" in rule
    if found := _days_left_out(low, repeat):
        return text[found.start():found.end()]
    for n, pattern in enumerate(_LIMITS):
        for found in () if yearly and n == 3 else pattern.finditer(low):
            at, end = found.span("said" if n == 1 else 0)
            if end <= repeat[0] or at >= repeat[1]:
                return text[at:end]
    period = _LONG[{"DAILY": "day", "WEEKLY": "week", "MONTHLY": "month", "YEARLY": "year"}[re.match(r"FREQ=(\w+)", rule)[1]]]
    for found in _FOR_SO_LONG.finditer(low):
        if _LONG[found["u"]] * (_amount(found["n"] or "one") or 3) > period:
            return found[0]
    many = _SO_MANY.match(low[repeat[1]:])
    return many[0].strip(" ,") if many else ""


_ENDS_ON = lazy_compile(r"(?:up\s)?(until|till|til|through|ending|ends|stopping|before|to|-)\s(?:on\s)?(?:the\s)?(.+)")
#: A day one can point at. A month, a season or a year alone ("until march") is two dates to two people.
_ONE_DAY = lazy_compile(rf"(?<!\d)\d{{1,2}}(?!\d)|(?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|^(?:{HOLIDAY_NAMES})$")


#: A whole month as an end: "until march" stops before it, "until the end of march" or "through march" takes it in.
_A_MONTH = lazy_compile(rf"(?:(?P<part>start|beginning|middle|end)\sof\s(?:the\s)?)?(?P<month>{_MONTH}|spring|summer|autumn|winter)(?:\s(?P<year>(?:19|20)\d\d))?")
#: "until 2027" stops before it, "through 2027" or "until the end of 2027" takes it in.
_A_YEAR = lazy_compile(r"(?:(?P<part>start|beginning|end)\sof\s(?:the\s)?)?(?P<year>20\d\d)")


def _ends_on(low: str) -> tuple[str, object] | None:
    """"until march" or "before 1 march": the month or the day a repeat stops at."""
    if not (found := _ENDS_ON.fullmatch(low)):
        return None
    if month := _A_MONTH.fullmatch(found[2]):
        part = month["part"] or ("end" if found[1] in ("through", "to", "-") else "start")
        part, year = {"beginning": "start"}.get(part, part), int(month["year"] or 0)
        if first := _season_first_months().get(month["month"]):  # three months from its first
            number = (first + {"start": 0, "middle": 1, "end": 2}[part] - 1) % 12 + 1
            return "month", (number, part, year + (number < first) if year else 0)
        return "month", (_MONTHS[month["month"]], part, year)
    if year := _A_YEAR.fullmatch(found[2]):
        inside = year["part"] == "end" or (not year["part"] and found[1] in ("through", "to", "-"))
        return "on" if inside else "before", f"31 December {year['year']}" if inside else f"1 January {year['year']}"
    if _ONE_DAY.search(found[2]):
        return ("before" if found[1] == "before" else "on", found[2])
    return None


def end_said(limit: str) -> tuple[str, object] | None:
    """What a limit's words end a repeat on: ("on" or "before", the day's words), ("days" | "months" | "times", how
    many). None for days left out, which no stored rule says, and for an end too vague to keep."""
    low = limit.lower()
    if found := _FOR_SO_LONG.fullmatch(low):
        said, unit = found["n"] or "one", found["u"]
        if said in ("a few", "several") or unit == "term" or not (n := _amount(said)):
            return None
        return ("months", n * (12 if unit == "year" else 1)) if unit in ("month", "year") else ("days", n * _LONG[unit])
    if re.fullmatch(r"(?:for\s)?(?:x\s?\d{1,3}|\d{1,3}x|\w+\s(?:times|sessions|occurrences|goes))", low):
        word = re.search(r"\d+", low)
        n = int(word[0]) if word else _amount(low.removeprefix("for ").split()[0])
        return ("times", n) if n else None
    return _ends_on(low)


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
    freq = {"day": "DAILY", "week": "WEEKLY", "fortnight": "WEEKLY", "month": "MONTHLY", "quarter": "MONTHLY", "year": "YEARLY"}[unit]
    plural = "s" if interval > 1 and not other else ""
    interval *= {"fortnight": 2, "quarter": 3}.get(unit, 1)
    rule = [f"FREQ={freq}"] + ([f"INTERVAL={interval}"] if interval > 1 else [])
    if monthday:
        rule.append(f"BYMONTHDAY={int(monthday)}")
    return rule, words + unit + plural


def _adverb_rule(adverb: str) -> list[str]:
    """The rule for "daily", "nightly", "weekly", "fortnightly", "monthly", "yearly", "annually"."""
    freq = {"daily": "DAILY", "nightly": "DAILY", "weekly": "WEEKLY", "fortnightly": "WEEKLY", "monthly": "MONTHLY", "quarterly": "MONTHLY",
            "yearly": "YEARLY", "annually": "YEARLY"}[adverb]
    rule = [f"FREQ={freq}"] + ([f"INTERVAL={every}"] if (every := {"fortnightly": 2, "quarterly": 3}.get(adverb)) else [])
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
        said = "last" if found["end"] else (found["day"] or found["on"]).split(" ")[0]
        day = 31 if said == "last" else ORDINALS.get(said) or int(re.sub(r"\D", "", said))
        if 1 <= day <= 31:
            yield found, ["FREQ=MONTHLY", f"BYMONTHDAY={day}"]
    for found in _rx("nth_weekday").finditer(low):
        every, nth, name, month = found.groups()
        if every or month:
            yield found, ["FREQ=MONTHLY", f"BYDAY={_ORDINAL_N[nth]}{name[:2].upper()}"]


def _working_day_rules(low: str):  # noqa: ANN202
    """(match, rule) for a month's first or last working day. A working day leaves public holidays out, a weekday not."""
    for found in _rx("working_day").finditer(low):
        if not (found["every"] or found["each"] or found["month"]):
            continue
        rule = ["FREQ=MONTHLY", "BYDAY=MO,TU,WE,TH,FR", f"BYSETPOS={1 if found['at'] == 'first' else -1}"]
        if found["kind"] != "week":
            rule.append(f"HOLIDAYS={home_region() or UNKNOWN}")
        yield found, rule


def _days_of_monthly(low: str):  # noqa: ANN202
    """(match, rule) for "monthly" and for each day said apart from it, both the one rule: "monthly pay card on 31st"."""
    monthly = _rx("monthly").search(low)
    apart = [m for m in _rx("its_day").finditer(low) if 1 <= int(m["day"]) <= 31 and not _MONTH_BEFORE.search(low[:m.start()])] if monthly else []
    for found in apart:
        yield found, ["FREQ=MONTHLY", f"BYMONTHDAY={int(found['day'])}"]
    if len(apart) == 1:
        yield monthly, ["FREQ=MONTHLY", f"BYMONTHDAY={int(apart[0]['day'])}"]


def _named_repeats(low: str, bare: bool):  # noqa: ANN202
    """(match, rule, words) for every way a repeat is said."""
    if bare:
        for found, rule in _days_of_monthly(low):
            yield found, rule, rule_words(";".join(rule))
    every = [(found, *_every_rule(*found.groups())) for found in _rx("every").finditer(low)]
    yield from every
    #: "weekly review every friday": with an "every ..." said, "weekly" is the thing's name, not a second repeat (Brief 66's sweep).
    for found in () if every else _rx("adverb").finditer(low):
        yield found, _adverb_rule(found.group(1)), found.group(1)
    for found in _rx("once").finditer(low):
        yield found, *_every_rule(None, None, found.group(1), None)
    for found in _rx("plural_day").finditer(low):
        yield found, _weekly(_codes_of(found.group(1))), "every " + found.group(1)[:-1]
    for found, rule in (*_days_rules(low, bare), *_month_rules(low), *_working_day_rules(low)):
        yield found, rule, rule_words(";".join(rule))


#: The part of the day said after the repeat's days: "every tuesday night", "mondays in the evening".
_PART_SAID = lazy_compile(r"\s+(?:in the\s+|at\s+)?(morning|afternoon|evening|night)\b")


def repeat_cands(low: str, clock_after: ClockAfter, bare: bool = False) -> list[tuple]:
    """Every recurrence `low` says, as `recognise`'s candidates, each with the clock said right after it."""
    out = []
    for found, rule, words in _named_repeats(low, bare):
        end, evening = found.end(), any(r in ("BYHOUR=18", "BYHOUR=20") for r in rule)
        timed = any(r.startswith("BYHOUR") for r in rule)
        part = None if timed else _PART_SAID.match(low, end)
        if part:
            end, evening = part.end(), part[1] in ("evening", "night")
            rule = [*rule, f"BYHOUR={_PARTS[part[1]]}", "BYMINUTE=0"]
            words += f" {part[1]}"
        clock = clock_after(low, end, evening)
        if clock is not None:
            at, used = clock
            rule = [r for r in rule if not r.startswith(("BYHOUR", "BYMINUTE"))] + [f"BYHOUR={at.hour}", f"BYMINUTE={at.minute}"]
            end += used
            words += f" at {at:%H:%M}"
        out.append((found.start(), end, "recurrence", ";".join(rule), words, 0))
    return out
