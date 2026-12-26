"""The day a guess can be marked: the day or period it names, else the end of the length of time it gives.

The time words themselves are read by `ai/recognise_windows.py`, as everywhere else ("this summer" follows the
person's hemisphere). What is here is what a guess does with them: "by June" can be marked as June starts and "in June"
only once it is over; "takes 5 weeks" runs from when it was written, or from the day it names.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from tessellate.ai import recognise_windows as windows
from tessellate.core import calendar_words

_I = re.IGNORECASE
_SEASON = r"spring|summer|autumn|fall|winter"
_MONTH = calendar_words.MONTH_ALT_LOWER
_COUNT = r"\d{1,3}|an?|(?:a )?couple(?: of)?|(?:a )?few|half a|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|eighteen|twenty"
_UNIT = r"minute|min|hour|hr|day|week|wk|weekend|fortnight|month|year|yr|decade"
_LONG = {"min": "minute", "hr": "hour", "wk": "week", "weekend": "week", "yr": "year"}
_WORDS = {"a": 1, "an": 1, "half a": 1, "couple": 2, "few": 3, "fifteen": 15, "eighteen": 18, "twenty": 20} | {
    word: n for n, word in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)
}
_DAYS_IN = {"minute": 0, "hour": 0, "day": 1, "week": 7, "fortnight": 14}

#: Ways of putting a time that the shared reader does not take, as ones it does.
_SAME = [
    (re.compile(pattern, _I), put)
    for pattern, put in (
        (r"\b(?:tmrw|tmr|tmoro|2moro|tomoz|overnight|(?:first thing )?in the morning)\b", "tomorrow"),
        (r"\b(?:lunch(?:time)?|tea ?time|bedtime|dinner ?time|half[- ]time|full[- ]time|midnight|(?:the )?end of (?:the )?day|eod|2nite)\b", "tonight"),
        (r"\b(?:the )?(?:year(?: is|'s) out|year[- ]end|end of (?:the |this )?year)\b", "the end of the year"),
        (r"\b(?:the )?month(?: is|'s) out\b", "the end of the month"),
        (rf"\b(?P<x>{_MONTH}) is out\b", r"end of \g<x>"),
        (rf"\bmid[- ](?P<x>{_MONTH})\b", r"15 \g<x>"),
        (rf"\bearly[- ](?:in )?(?P<x>{_MONTH})\b", r"10 \g<x>"),
        (rf"\blate[- ](?P<x>{_MONTH})\b", r"end of \g<x>"),
        (r"\b(?:the )?(?:end of )?q1\b", "end of March"),
        (r"\b(?:the )?(?:end of )?q2\b", "end of June"),
        (r"\b(?:the )?(?:end of )?q3\b", "end of September"),
        (r"\b(?:the )?(?:end of )?q4\b", "the end of the year"),
        (rf"\b(?P<by>by|before|until|till|come)(?: the)? (?P<x>{_SEASON}|20\d\d)\b", r"\g<by> in \g<x>"),
        (rf"\bcome (?P<x>{_MONTH})\b", r"by \g<x>"),
        (r"\bwithin the hour\b", "within one hour"),
        #: "Prices fall next year" is not next autumn.
        (r"(?<!\bin )(?<!\bby )(?<!\bthis )(?<!\bnext )(?<!\bthe )(?<!\bbefore )(?<!\buntil )(?<!\blast )\bfall\b", "drop"),
    )
]
#: "by June", "before the weekend": the day it starts is the day it can be marked.
_BY = re.compile(r"\b(?:by|before|until|till|come)(?: the)?(?: start of)? $", _I)
#: A length of time, in any words around it, but not one that has gone, is somebody's age or is a rate.
_SPAN = re.compile(
    rf"(?<![\w.,/:$£€])(?:(?:{_COUNT}) ?(?:to|or|-|–) ?)?(?P<n>{_COUNT})(?: more| another| good| full| solid| whole)?[- ]?(?P<unit>{_UNIT})s?\b"
    r"(?!'?s? (?:ago|old|late|early|ahead|notice|earlier|later than|in a row|running|since)\b|[- ]old\b| (?:a|per|every|each) )",
    _I,
)
_FROM = re.compile(r"\b(?:after|from|starting(?: on)?)\b(?P<rest>[^,.;]+)", _I)


def _later(start: date, n: int, unit: str) -> date:
    if unit in _DAYS_IN:
        return start + timedelta(days=n * _DAYS_IN[unit])
    months = start.month - 1 + n * {"month": 1, "year": 12, "decade": 120}[unit]
    year, month = start.year + months // 12, months % 12 + 1
    return _day_in(year, month, start.day)


def _day_in(year: int, month: int, day: int) -> date:
    """`day` of that month, or its last when it has fewer."""
    first_of_next = date(year + month // 12, month % 12 + 1, 1)
    return min(date(year, month, 1) + timedelta(days=day - 1), first_of_next - timedelta(days=1))


def _named(said: str, start: date) -> date | None:
    """The latest day the words name, on or after `start`."""
    found = []
    for at, _end, phrase in windows.find(said):
        span = windows.span(phrase, start, "future")
        if span is None:
            continue
        first, last, _grain = span
        #: "before June" reads as all the time up to it.
        inner = re.match(r"(?:by|before|until|till)\s+(.+)", phrase, _I)
        if inner or _BY.search(said[:at]):
            named = windows.span(inner.group(1), start, "future") if inner else span
            first = (named or span)[0]
            #: "By March", written in March, is the next one. "By the weekend", written on its Sunday, is today.
            day = first if first > start or last - first < timedelta(days=20) else _day_in(first.year + 1, first.month, 1)
            day = max(day, start) if last >= start else day
        else:
            day = last
        if day >= start:
            found.append(day)
    return max(found, default=None)


def _length(said: str) -> tuple[int, str] | None:
    spans = [m for m in _SPAN.finditer(said) if not re.search(r"\b(?:last|past|previous|for the) $", said[: m.start()], _I)]
    if not spans:
        return None
    n, unit = re.sub(r"^a (?=few|couple)| of$", "", spans[-1].group("n").lower()), spans[-1].group("unit").lower()
    return (int(n) if n.isdigit() else _WORDS[n]), _LONG.get(unit, unit)


#: How long ago a day may be and still be the one meant by words marked now.
_JUST_GONE = timedelta(days=31)
_NEXT_YEARS = timedelta(days=300)


def just_gone(sentence: str, written: datetime) -> date | None:
    """The day a sentence names that had only just gone when it was written: "on December 20", written on the 26th, is
    not next year's. Only for a guess marked by hand: the reader never takes a sentence about what has happened."""
    start = written.date()
    said = sentence.replace("’", "'")
    ahead = _named(said, start)
    if ahead is not None and ahead - start < _NEXT_YEARS:
        return None
    spans = [windows.span(phrase, start, "past") for _at, _end, phrase in windows.find(said)]
    return max((span[1] for span in spans if span and start - _JUST_GONE <= span[1] < start), default=None)


def when(sentence: str, written: datetime) -> date | None:
    """The day a guess written then can be marked, or None when it names no time."""
    said = sentence.replace("’", "'")
    for pattern, put in _SAME:
        said = pattern.sub(put, said)
    start = written.date()
    length = _length(said)
    if length and (anchor := _FROM.search(said)):
        begins = _named(re.sub(r"^ (?:in|on) ", " in ", anchor.group("rest")), start)
        if begins is not None:
            #: "Starting in June" starts as it does.
            month = next((n for n, name in enumerate(calendar_words.MONTHS_LOWER, 1) if re.search(rf"\bin {name}\b", anchor.group("rest"), _I)), None)
            return _later(date(begins.year, month, 1) if month else begins, *length)
    named = _named(said, start)
    if named is not None or length is None:
        return named
    return _later(start, *length)
