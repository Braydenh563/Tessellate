"""Answers the app works out itself, with no note and no model (CHAT_PLAN
Phase 6, decision 41: the `computed` sentence, the third allowed kind beside
quoted and measured).

A sum, a unit or currency conversion, the time and the date, a count of days
to or from a date, a roll of a die. Each reads the question by a fixed
pattern, works the value out by rule (our own unit table, our own bounded
arithmetic in `arithmetic.py`, `when.span` for dates) and says it as one
sentence, followed by how the question was read ("Read as 5 miles in
kilometres."), so a misreading is visible rather than silent.

Nothing here reads a note and nothing leaves the computer: a currency answer
reads `currency_rates` and says where each rate is from; the weather is
said to be something the app does not know.

`answer(question, now, salt)` returns the parts, `[(kind, text), ...]`, with
kind "computed" for a worked-out sentence and "phrase" for a fixed line of
`composer.PHRASES` (named by key), or None for a question that is not one of
these. `kind_of(question)` says which utility a question is, for the router.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import math
import re

from tessellate.ai.currency_rates import (  # noqa: F401 (re-exported: a dated table, never fetched by an answer)
    current_rates,
    source_said,
)
from tessellate.core.listing import listed, numbered
from tessellate.core import cjk, clock, text_memo
from tessellate.core.lazyre import kept_rx, lazy_compile
import sys
from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple

from tessellate.ai import arithmetic, recognise, recognise_questions, recognise_units, utilities_decline, writing_acts
from tessellate.ai import when as when_words
from tessellate.ai.units_said import _number, _one, _said, compound as _compound, pair as _pair_of
from tessellate.core.calendar_words import MONTHS, MONTHS_SHORT_LOWER, ORDINALS, WEEKDAYS, localised_days

# --- units -----------------------------------------------------------------------

#: name -> (dimension, size in the dimension's base unit, the name said): the
#: recogniser's table (CHAT_PLAN decision 46), so a unit the chips read is a
#: unit this converts.
UNITS = recognise_units.UNITS

_UNIT_NAMES = "|".join(sorted((re.escape(n) for n in UNITS), key=len, reverse=True))
NUMBER = r"(-?\d+(?:[.,]\d+)?)"
#: What a person puts before a conversion: "what is 7000 km in miles" was a web
#: search while "7000 km in miles" was worked out (INBOX 1550).
_LEAD = r"(?:convert\s+|(?:what(?:'s|\s+is|\s+are)|whats|how\s+much\s+(?:is|are))\s+)?"
def _compile_convert() -> tuple:
    return (
    re.compile(rf"^{_LEAD}{NUMBER}\s*({_UNIT_NAMES})\s+(?:to|into|in|as)\s+({_UNIT_NAMES})$", re.I),
    re.compile(rf"^how many\s+({_UNIT_NAMES})\s+(?:is|are|in|make|makes|equals?)\s+(?:a|an|{NUMBER})\s*({_UNIT_NAMES})$", re.I),
    re.compile(rf"^how (?:much|far|long|heavy|big|hot|cold) is\s+{NUMBER}\s*({_UNIT_NAMES})\s+in\s+({_UNIT_NAMES})$", re.I),
    #: A compound amount, "3 hours 20 minutes to minutes", "5 feet and 10 inches in cm" (L-chat-388).
    re.compile(rf"^{_LEAD}{NUMBER}\s*({_UNIT_NAMES})(?:,|\s+and)?\s+{NUMBER}\s*({_UNIT_NAMES})\s+(?:to|into|in|as)\s+({_UNIT_NAMES})$", re.I),
    )

# --- currency (decision 43: a dated table, never fetched) ----------------------------

_CURRENCY_NAMES = recognise_units.CURRENCY_NAMES
_MONEY_NAMES = "|".join(sorted((re.escape(n) for n in _CURRENCY_NAMES), key=len, reverse=True))
def _compile_money() -> tuple:
    return (
        re.compile(rf"^{_LEAD}({_MONEY_NAMES})?\s*{NUMBER}\s*({_MONEY_NAMES})?\s+(?:to|into|in)\s+({_MONEY_NAMES})$", re.I),
    )


#: The two long patterns compile on first use (a few hundred unit names make
#: them the slowest part of importing the composer).
_PATTERNS: dict[str, tuple] = {}


def _patterns(name: str) -> tuple:
    if name not in _PATTERNS:
        _PATTERNS[name] = _compile_convert() if name == "convert" else _compile_money()
    return _PATTERNS[name]

# --- the clock, dates, chance ----------------------------------------------------------

_CLOCK = lazy_compile(r"^(?:what(?:'s| is) the time|what time is it|whats the time|the time|time)(?: now| right now)?$", re.I)
_TODAY = lazy_compile(
    r"^(?:what(?:'s| is) (?:the )?(?:date|day)(?: today| it)?|what day is it(?: today)?|what(?:'s| is) today(?:'s date)?|"
    r"today'?s date|what date is it(?: today)?|what(?:'s| is) the date today|what the date is today|what today'?s date is|what day of the week is it(?: today)?|"
    r"today'?s date is what(?: exactly)?|today is what day|the date today|the date|what is the date)$",
    re.I,
)
_YEAR = lazy_compile(r"^what (?:year|month) is it(?: now)?$", re.I)
#: "15% of 240" (CHAT_PLAN section 7 row 1: it quoted a note instead of 36).
_PERCENT = lazy_compile(r"^(?:what(?:'s| is)\s+|whats\s+|how much is\s+|work out\s+|calculate\s+)?(?:an?\s+)?(-?\d+(?:\.\d+)?)\s*(?:%|percent|per cent)\s+(of|off|tip on|tip for|tip of)\s+(-?\d[\d,]*(?:\.\d+)?)$", re.I)
#: "half of 90", "a third of 240", "three quarters of 60": a share said in words.
_SHARE = lazy_compile(r"^(?:what(?:'s| is)\s+|whats\s+|how much is\s+)?(half|a third|a quarter|two thirds|three quarters) of (-?\d[\d,]*(?:\.\d+)?)$", re.I)
_SHARES = {"half": (1, 2), "a third": (1, 3), "a quarter": (1, 4), "two thirds": (2, 3), "three quarters": (3, 4)}
#: "how many days between 1 March and 2 April" (INBOX 1550): two days the
#: device can count between, so never the web or the notes.
_BETWEEN = lazy_compile(r"^(?:how many\s+)?(days|weeks)\s+(?:are there\s+)?(?:between|from)\s+(\S.*?)\s+(?:and|to|until|till)\s+(\S.*)$", re.I)
_WEEKDAY_OF = lazy_compile(r"^what (?:day(?: of the week)?|weekday) (?P<verb>is|was|will be|falls on|will|does) (?P<what>\S.*?)(?: be| fall(?: on)?)?$", re.I)
_DIE = lazy_compile(r"^(?:roll|throw)\s+(?:a\s+|one\s+|the\s+)?(?:die|dice|d6)$|^roll\s+(?:an?\s+)?(\d{1,2})?d(\d{1,3})$", re.I)
_COIN = lazy_compile(r"^(?:flip|toss)\s+a\s+coin$|^heads or tails$", re.I)
_PICK = lazy_compile(r"^(?:(?:pick|choose|give me)\s+a\s+(?:random\s+)?|(?:a\s+)?random\s+)number\s+(?:between|from)\s+(-?\d{1,6})\s+(?:and|to)\s+(-?\d{1,6})$", re.I)
_WEATHER = lazy_compile(r"\b(?:weather|forecast|temperature outside|going to (?:rain|snow)|will it (?:rain|snow)|need an umbrella|(?:hot|cold|warm) is it outside)\b", re.I)
_TRANSLATE = lazy_compile(r"^(?:translate|say) \S.* (?:in|into|to) (?:french|spanish|german|italian|portuguese|dutch|japanese|chinese|korean|arabic|russian|hindi|greek|swedish|polish|turkish)$", re.I)
#: **Generative asks** (audit 1028 E24): a model writes these, the composer
#: only quotes. One list of verbs and one of things made; a note, a reminder or
#: a list is the app's own act and is never in it. "Outline" and "report"
#: are left out: "give me an outline of the databases lecture" is read from the notes.
GENERATIVE_VERBS = (
    "write", "draft", "compose", "generate", "create", "make", "produce", "prepare", "come up with", "put together",
    "build",
)
GENERATIVE_THINGS = (
    "essay", "poem", "story", "song", "lyrics", "speech", "toast", "joke", "haiku", "limerick", "paragraph", "intro", "introduction",
    "conclusion", "cover letter", "letter", "email", "e-mail", "message", "text message", "text", "caption", "tweet", "bio", "blurb",
    "article", "blog post", "script", "timetable", "study plan", "revision plan", "revision schedule", "study schedule",
    "meal plan", "workout plan", "training plan", "lesson plan", "plan", "schedule", "itinerary", "slogan", "pitch", "thank you note",
)
_THING = "|".join(sorted((re.escape(t) for t in GENERATIVE_THINGS), key=len, reverse=True))
#: Words that end the run of adjectives before the thing ("make a note about my essay").
_NOT_AN_ADJECTIVE = r"(?:note|notes|reminder|reminders|list|checklist|about|of|for|to|on|my|in|from|with|called|that|which)\b"
_ADJECTIVES = r"(?:(?!" + _NOT_AN_ADJECTIVE + r")[\w'-]+ ){0,3}?"
#: The verbs that make something (write, draft ...) may leave the article out;
#: "give me", "get me" and "I need" ask for a thing, so they need "a" or "some"
#: ("give me my schedule" is the notebook's, not a request to write one).
_GENERATE = lazy_compile(
    r"^(?:(?:help me|i need you to|i want you to|i'd like you to) )?(?:"
    r"(?:" + "|".join(re.escape(v) for v in GENERATIVE_VERBS) + r") (?:me |us )?(?:(?:an?|some) )?" + _ADJECTIVES + r"(?:" + _THING + r")\b(?! (?:bigger|larger|smaller|big|small|huge|tiny|size)\b)"  # "make the text bigger" sizes the text, writes nothing
    r"|(?:give me|get me|i need|i want|i'd like) (?:an?|some) " + _ADJECTIVES + r"(?:" + _THING + r")\b)",
    re.I,
)
#: "give me a joke" is told one, as "tell me a joke" is; a model is for a joke written to order.
_A_JOKE = lazy_compile(r"^(?:give me|get me|i need|i want|i'd like) (?:an?|some) (?:[\w'-]+ ){0,3}?jokes?$", re.I)
#: "explain the Krebs cycle simply": a plain-words rewrite of knowledge no note holds.
_EXPLAIN_SIMPLY = lazy_compile(
    r"^explain \S.*(?:\bsimply$|\bin (?:simple|plain|easy) (?:terms|words|english|language)$|\blike i(?:'m| am) (?:5|five|a (?:child|kid))$|\bto a (?:child|kid|beginner)$|\beli5$)",
    re.I,
)



def _clean(question: str) -> str:
    text = " ".join(str(question or "").replace("?", " ").split()).strip(" .!")
    text = re.sub(r"^(?:hey|hi|ok|okay|so|please|can you|could you|tell me|do you know|let me know)[, ]+", "", text, flags=re.I)
    text = re.sub(r"^i(?:'d| would| wanna| want| need)?(?: like)?(?: to)? know[, ]+", "", text, flags=re.I)
    text = re.sub(r"^(?:can you |could you |please )?(?:tell me |work out |calculate )", "", text, flags=re.I)
    #: "What does 1.5 kg convert to in pounds", "what is 1.5 kg converted to pounds": a conversion (L-chat-388).
    text = re.sub(r"^what (?:does|do|is|are|would) (.{1,80}?) (?:convert(?:ed)?|come|work out|equal|make) (?:to )?(?:in(?:to)? )?(?=[^ ]+$|[^ ]+ [^ ]+$)", r"convert \1 to ", text, flags=re.I)
    #: "How many minutes is 2 hours and 15 minutes", the other way round; single spaces, digits apart from letters (CodeQL).
    text = re.sub(r"^how many (\w+) (?:is|are|in|make|makes|equals?) (-?\d[\d.]* ?[^\W\d_]+(?:,| and)? -?\d[\d.]* ?[^\W\d_]+)$", r"convert \2 to \1", text, flags=re.I)
    return re.sub(r"(?:,| |, )(?:please|thanks)$", "", text, flags=re.I).strip()


def _day_words(day: date) -> str:
    return localised_days(f"{WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]} {day.year}")


def _temperature(value: float, src: str, dst: str) -> float:
    celsius = value if src == "°C" else (value - 32) * 5 / 9 if src == "°F" else value - 273.15
    return celsius if dst == "°C" else celsius * 9 / 5 + 32 if dst == "°F" else celsius + 273.15


#: The metric cup and spoons; the unit table holds the US ones.
_METRIC_ML = {"cups": 250, "tablespoons": 15, "teaspoons": 5}


def _also(value: float, a: tuple, b: tuple) -> tuple[str, str]:
    """(more of the answer, a line on which size is meant): stones with their pounds, the other cup, the other gigabyte."""
    if b[2] == "stone" and a[2] not in ("stone", "pounds"):
        stones, pounds = divmod(round(value * a[1] / UNITS["lb"][1], 1), 14)
        return f", or {_said(stones)} st {_said(round(pounds, 1))} lb", ""
    if a[2] in _METRIC_ML and b[2] == "millilitres":
        return "", f" That is the US size; metric {a[2]} of {_METRIC_ML[a[2]]} ml make {_said(value * _METRIC_ML[a[2]])} ml."
    if b[2] in _METRIC_ML and a[2] == "millilitres":
        many = value / _METRIC_ML[b[2]]
        return "", f" That is the US size; it is {_said(many)} metric {_one(many, b[2])} of {_METRIC_ML[b[2]]} ml."
    if a[0] == "data" and {a[1], b[1]} & {1e3, 1e6, 1e9, 1e12} and a[2].endswith("bytes") and b[2].endswith("bytes"):
        return "", " Counted in 1,000s; some systems use 1,024."
    return "", ""


def _convert(text: str) -> list[tuple] | None:
    for index, pattern in enumerate(_patterns("convert")):
        match = pattern.match(text)
        if not match:
            continue
        if index == 3:
            return _compound(match)
        if index == 1:
            dst, raw, src = match.group(1), match.group(2) or "1", match.group(3)
        else:
            raw, src, dst = match.group(1), match.group(2), match.group(3)
        a, b = UNITS[src.lower()] if src.lower() in UNITS else UNITS[src], UNITS[dst.lower()] if dst.lower() in UNITS else UNITS[dst]
        if "tons" in (a[2], b[2]):
            return [("computed", "A ton is three different weights: metric tonnes (1,000 kg), US short tons (907 kg) or UK long tons (1,016 kg). Which one do you mean?")]
        if a[0] != b[0]:
            return [("computed", f"{a[2].capitalize()} and {b[2]} measure different things ({a[0]} and {b[0]}), so one does not convert to the other.")]
        value = _number(raw)
        result = _temperature(value, a[2], b[2]) if a[0] == "temperature" else value * a[1] / b[1]
        also, note = _also(value, a, b)
        return [
            ("computed", f"{_said(value)} {_one(value, a[2])} is {_said(result)} {_one(result, b[2])}{also}.{note}"),
            ("computed", f"\nRead as {_said(value)} {_one(value, a[2])} in {b[2]}.{recognise_units.below_zero(a[0], value)}"),
        ]
    if halves := _pair_of(text, _patterns("convert")):
        said = [(_convert(half) or [("computed", "")])[0][1] for half in halves]
        return [("computed", " ".join(said))]
    return None


def _is_conversion(text: str) -> bool:
    patterns = _patterns("convert")
    return any(p.match(text) for p in patterns) or _pair_of(text, patterns) is not None


def _currency(text: str) -> list[tuple] | None:
    rates, _newest = current_rates()
    for pattern in _patterns("money"):
        match = pattern.match(text)
        if not match:
            continue
        before, raw, after, dst = match.groups()
        src_name = (before or after or "").lower()
        if not src_name:
            return None
        src, target = _CURRENCY_NAMES.get(src_name), _CURRENCY_NAMES.get(dst.lower())
        if not src or not target or src not in rates or target not in rates:
            return None
        value = _number(raw)
        result = value / rates[src] * rates[target]
        return [
            ("computed", f"{_said(value)} {src} is about {_said(result)} {target} at {source_said(src, target)}."),
            ("computed", f"\nRead as {_said(value)} {src} in {target}."),
        ]
    return None


def _salted(salt: str, text: str, low: int, high: int) -> int:
    digest = hashlib.sha1(f"{salt}|{text.lower()}".encode()).digest()
    return low + int.from_bytes(digest[:4], "big") % (high - low + 1)


def _days_to_or_from(asked: tuple, today: date, question: str) -> list[tuple] | None:
    """"How many days until X" (future) or "since X" (past), or None when X is no day."""
    found = when_words.span(asked[1], today, asked[0] if asked[0] == "future" else "past")
    if found is None:
        return None
    gap = recognise_questions.asked_gap(question, found[0], today)
    if asked[0] != "future":
        return [("computed", f"{_day_words(found[0])} was {gap} ago."), ("computed", f"\nRead as the days from {recognise.proper_days(asked[1])} to today.")]
    days = (found[0] - today).days
    if days < 0:
        return [("computed", f"{_day_words(found[0])} was {gap} ago."), ("computed", f"\nRead as the days from today to {recognise.proper_days(asked[1])}.")]
    return [
        ("computed", f"{_day_words(found[0])} is {gap} away." if days else "That is today."),
        ("computed", f"\nRead as the days from today to {recognise.proper_days(asked[1])}."),
    ]


def _offset_day(offset: tuple, today: date) -> list[tuple] | None:
    """"What is 3 days ago" or "in two weeks" as the day it lands on."""
    amount, unit, ago = offset
    phrase = f"{amount} {unit} ago" if ago else f"in {amount} {unit}"
    found = when_words.span(phrase, today, None)
    if found is None:
        return None
    return [("computed", f"{amount.capitalize() if not amount.isdigit() else amount} {unit} {'ago' if 'ago' in phrase else 'from today'} is {_day_words(found[0])}.")]


def _weekday_of(match: re.Match, today: date) -> list[tuple] | None:
    """"What day of the week is 3 March" as its weekday."""
    #: "What day was 25 December", asked on the 26th, is yesterday's, not next year's (L-chat-3666).
    gone = match.group("verb").lower() == "was"
    found = when_words.span(match.group("what"), today, "past" if gone else "future")
    if found is None or found[2] != "day":
        return None
    verb = "was" if found[0] < today else "is"
    which = f", the {'last one up to' if gone else 'next one from'} today" if _comes_round(match.group("what"), today) else ""
    return [("computed", f"{localised_days(f'{found[0].day} {MONTHS[found[0].month - 1]} {found[0].year}')} {verb} a {WEEKDAYS[found[0].weekday()]}."),
            ("computed", f"\nRead as {match.group('what')}{which}.")]


def _span_words(start: date, end: date) -> str:
    """"36 years, 8 months and 11 days" from `start` up to `end` (start first)."""
    months = (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day)
    back = date(start.year + (start.month - 1 + months) // 12, (start.month - 1 + months) % 12 + 1, 1)
    days = (end - back.replace(day=min(start.day, 28))).days - (start.day - min(start.day, 28))
    parts = [(months // 12, "year"), (months % 12, "month"), (days, "day")]
    said = [numbered(n, w) for n, w in parts if n]
    return listed(said) or "0 days"


def _age_of(phrase: str, today: date) -> list[tuple] | None:
    """T4: "how old is 3 March 1990" as years, months and days, from the date to today."""
    found = when_words.span(phrase, today, "past")
    if found is None or found[2] != "day":
        return None
    day = found[0]
    first, last = sorted((day, today))
    ago = "ago" if day <= today else "from today"
    return [("computed", f"{_day_words(day)} is {_span_words(first, last)} {ago}." if day != today else "That is today."),
            ("computed", f"\nRead as the time from {phrase} to today.")]


def _dates(text: str, now: datetime) -> list[tuple] | None:
    today = now.date()
    asked = recognise_questions.days_question(text)
    if asked:
        return _days_to_or_from(asked, today, text)
    offset = recognise_questions.offset_question(text)
    if offset:
        return _offset_day(offset, today)
    match = _WEEKDAY_OF.match(text)
    if match:
        return _weekday_of(match, today)
    phrase = recognise_questions.age_question(text)
    return _age_of(phrase, today) if phrase else None


def _comes_round(phrase: str, today: date) -> bool:
    """True for a day that has a next one, "1 March" or "Friday": not one with its year said, nor "today" or "in 3 weeks"."""
    now, tomorrow, later = (when_words.span(phrase, today + timedelta(days=n), None) for n in (0, 1, 2000))
    return bool(now and tomorrow and later) and later[0] != now[0] and (tomorrow[0] - now[0]).days != 1


def _between(text: str, today: date) -> tuple[str, tuple[date, date]] | None:
    """The unit and the two days of "days between A and B", or None."""
    found = _BETWEEN.match(text)
    if not found:
        return None
    a, b = (when_words.span(found.group(i), today, None) for i in (2, 3))
    if not a or not b or a[2] != "day" or b[2] != "day":
        return None
    #: Each end read alone took its own nearest: in August "1 jan and 1 mar" was next January to last March, 306 days
    #: (L-chat-3666). The second is the first one after the first; a first that comes round is the last before a fixed second.
    if _comes_round(found.group(3), today):
        b = when_words.span(found.group(3), a[0], "future") or b
    elif _comes_round(found.group(2), today):
        a = when_words.span(found.group(2), b[0], "past") or a
    return found.group(1).lower(), (a[0], b[0])


def _between_answer(unit: str, days_: tuple[date, date]) -> list[tuple]:
    """"1 March to 2 April is 32 days", or in weeks and days when asked so."""
    a, b = days_
    gap = recognise_questions.gap_words(*sorted((a, b)), unit) if unit == "weeks" else numbered(abs((b - a).days), "day")
    return [("computed", f"{_day_words(a)} to {_day_words(b)} is {gap}."), ("computed", "\nRead as the days from the first to the second.")]


def now_day() -> date:
    """Today on the user's own clock, not the server's (audit 1028 K22).
    The settings as loaded, never `get_config()`, which would start the app
    from a unit test; with none, `user_now` is the server's zone."""
    from tessellate.core.config import loaded_user_now

    return loaded_user_now().date()


def until_subject(question: str) -> tuple[str, str] | None:
    """("future" or "past", the subject) of "how many days until the
    dentist", whose date only a note can give, or None."""
    text = _clean(question)
    asked = recognise_questions.days_question(text)
    if asked:
        return asked[0], re.sub(r"^(?:the|my|our)\s+", "", asked[1].strip(), flags=re.I)
    return None


#: A sum said in words (CHAT_PLAN A1): "5 plus 5", "12 times 7", "100
#: divided by 4", "2 to the power of 8", read as its symbols, which the
#: answer's "Read as" line then shows.
_SAID_OPS = (
    #: "15% of (650 + 140 + 45 + 30)": a share of a bracketed sum (L-chat-388).
    (r"(\d(?:\.\d+)?)\s*(?:%|percent|per cent) of\s*(?=\()", r"\1 / 100 * "),
    (r"\bmultiplied by\b|\btimes\b", "*"), (r"\bdivided by\b|\bover\b", "/"), (r"\bplus\b|\badded to\b", "+"),
    (r"\bminus\b|\btake away\b", "-"), (r"\bto the power of\b|\bto the\b", "^"), (r"\bsquared\b", "^ 2"), (r"\bcubed\b", "^ 3"),
    (r"\bmod(?:ulo)?\b", "%"),
)

#: Numbers said in words ("twelve plus thirty", "one hundred and five"), up to
#: the thousands: read as digits before the sum is (L-chat-22).
_UNITS_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                "sixteen seventeen eighteen nineteen").split()
_TENS_WORDS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_WORD_VALUE = {**{w: i for i, w in enumerate(_UNITS_WORDS)}, **{w: 20 + 10 * i for i, w in enumerate(_TENS_WORDS)}}
_WORD = "(?:" + "|".join(sorted(_WORD_VALUE, key=len, reverse=True)) + ")"
_WORD_NUMBER = lazy_compile(rf"\b{_WORD}(?:[ -](?:{_WORD}|hundred|thousand|and(?= {_WORD}\b)))*\b", re.I)


def _word_number(said: str) -> str:
    """"one hundred and five" as "105"; words that are no number stay as they were."""
    total = part = 0
    for word in re.split(r"[ -]", said.lower()):
        if word == "and":
            continue
        if word == "hundred":
            part = (part or 1) * 100
        elif word == "thousand":
            total, part = total + (part or 1) * 1000, 0
        else:
            part += _WORD_VALUE[word]
    return str(total + part)


#: The longer first, or "twenty-first" is read as "first".
_ORDINAL_WORD = lazy_compile(
    r"\b(?:" + "|".join(w.replace("-", "[ -]") for w in sorted(ORDINALS, key=len, reverse=True)) + r")\b", re.IGNORECASE)


#: "First, buy milk", "give me a second", "the third floor": an order or a moment, a day only beside its month.
_IN_ORDER = lazy_compile(r"first|second|third", re.IGNORECASE)
_A_MONTH = "(?:" + "|".join([*MONTHS, *MONTHS_SHORT_LOWER]) + ")"
_BEFORE_DAY = lazy_compile(rf"\b{_A_MONTH}\.? (?:the )?$", re.IGNORECASE)
_AFTER_DAY = lazy_compile(rf" of (?:{_A_MONTH}|(?:the|this|next|last|every|each) month)\b", re.IGNORECASE)
#: "Pay day is on the third", "due the second.": a day, with nothing it could be the third of after it.
_ON_DAY = lazy_compile(r"\b(?:on|due|by|until|from|before|after) the $", re.IGNORECASE)
_ENDS_THERE = lazy_compile(r"\s*(?:$|[.,;:!?)\n]|(?:at|and|or|for|with|is|was|every)\b)", re.IGNORECASE)
#: "No one knows", "which one", "one of them": nobody and somebody, never a count.
_NO_ONE = lazy_compile(
    r"\b(?:no|any|every|some|each|this|that|which|the|another|last|next|first|new|old|good) one\b|\bone(?= (?:of|day|another|who|that|is|was|has|can|should)\b)",
    re.IGNORECASE)


def _dated(text: str, said) -> bool:  # noqa: ANN001
    before = text[max(0, said.start() - 16):said.start()]
    return bool(_BEFORE_DAY.search(before) or _AFTER_DAY.match(text, said.end()) or (_ON_DAY.search(before) and _ENDS_THERE.match(text, said.end())))


def word_numbers(text: str) -> list[tuple[int, int, float]]:
    """(start, end, value) of each number `text` says in words: "two and a half" is 2.5; "no one" and "the third" are none."""
    def blank(m: re.Match) -> str:
        return " " * len(m.group(0))

    found = []
    for m in _WORD_NUMBER.finditer(_ORDINAL_WORD.sub(blank, _NO_ONE.sub(blank, text))):
        half = _AND_A_HALF.match(text, m.end())
        found.append((m.start(), half.end() if half else m.end(), float(_word_number(m.group(0))) + (0.5 if half else 0)))
    return found


_AND_A_HALF = lazy_compile(r" and a half\b", re.IGNORECASE)


def numbers_in_words(text: str) -> set[str]:
    """The figures `text` says in words, as digits: "the fourteenth" is 14, "starts at eight" 8 (L-chat-7454)."""
    places = {str(ORDINALS[m.group(0).lower().replace(" ", "-")]) for m in _ORDINAL_WORD.finditer(text) if not _IN_ORDER.fullmatch(m.group(0)) or _dated(text, m)}
    return places | {str(int(value)) for _start, _end, value in word_numbers(text)}


def _in_symbols(text: str) -> str:
    text = re.sub(r"^(?:how much is|what(?:'?s| is| does)|calculate|compute|work out)\s+", "", text, flags=re.I)
    text = re.sub(r" (?:equal|make|come to)$", "", " ".join(text.split()), flags=re.I)
    text = _WORD_NUMBER.sub(lambda m: _word_number(m.group(0)), text)
    for words, symbol in _SAID_OPS:
        text = kept_rx(words, re.I).sub(symbol, text)
    return text


def _sum_of(question: str, text: str) -> str | None:
    said = arithmetic.sum_in(question, refused=True) or arithmetic.sum_in(text, refused=True)
    if said:
        return said
    symbols = _in_symbols(text)
    return arithmetic.sum_in(symbols, refused=True) if symbols != text and re.search(r"\d", symbols) else None


#: A list's average and friends (CHAT_PLAN A1): "average of 3, 8, 10",
#: "what's the median of 1, 5, 9 and 12", "add up 10, 20, 30".
_LIST_OF = lazy_compile(
    r"^(?:what(?:'?s| is) )?(?:the )?(?P<what>average|mean|median|sum|total|biggest|largest|smallest|max(?:imum)?|min(?:imum)?|range)"
    r"(?: number)? (?:of|in|for) (?P<nums>.+)$|^add (?:up |together )?(?P<add>.+)$",
    re.I,
)
_LIST_WORDS = {"average": "mean", "biggest": "largest", "max": "largest", "maximum": "largest", "smallest": "smallest", "min": "smallest", "minimum": "smallest", "total": "sum"}
_ROOT = lazy_compile(r"^(?:what(?:'?s| is) )?(?:the )?(square|cube) root of (-?\d+(?:\.\d+)?)$", re.I)
#: "sqrt 144", "√2", "cbrt 27": the calculator's own spelling of a root (Utilities row 1, the 40-phrase set).
_ROOT_SIGN = lazy_compile(r"^(?:what(?:'?s| is) )?(sqrt|√|cbrt|∛)\s*\(?\s*(-?\d+(?:\.\d+)?)\s*\)?$", re.I)
#: "what is 7!", "factorial of 5": `_clean` drops a closing "!", so this reads the question (L-chat-22).
_FACTORIAL = lazy_compile(r"^(?:what(?:'?s| is) )?(?:(\d{1,3})!|(?:the )?factorial of (\d{1,3}))$", re.I)
#: 17! is the last below `arithmetic.MAX_MAGNITUDE`.
_FACTORIAL_MAX = 17
_MONTH_DAYS = lazy_compile(r"^how many days (?:are )?(?:there )?in (?P<month>[a-z]+)(?: (?P<year>\d{4}))?$", re.I)
_BORN = lazy_compile(r"^how old (?:is (?:someone|somebody|a person)|would i be|am i|are you)(?: if (?:i was|you were))? born in (?P<year>\d{4})$", re.I)
_CLOCK_SWAP = lazy_compile(
    r"^(?:what(?:'?s| is) )?(?P<time>\d{1,2}(?::\d{2})? ?(?:am|pm)?|noon|midnight) (?:in )?(?P<a>[a-z][a-z .'-]{1,40}?)(?: time)? (?:in|to|for) (?P<b>[a-z][a-z .'-]{1,40}?)(?: time)?$",
    re.I,
)


def _numbers(raw: str) -> list[float] | None:
    parts = [p for p in re.split(r"\s*(?:,|\band\b|\s)\s*", raw.strip()) if p]
    try:
        values = [float(p) for p in parts]
    except ValueError:
        return None
    return values if len(values) >= 2 else None


def _list_of(text: str) -> tuple[str, list[float]] | None:
    found = _LIST_OF.match(text)
    if not found:
        return None
    what = "sum" if found.group("add") else _LIST_WORDS.get(found.group("what").lower(), found.group("what").lower())
    values = _numbers(found.group("add") or found.group("nums"))
    return (what, values) if values else None


def _clock_swap(text: str) -> tuple | None:
    found = _CLOCK_SWAP.match(" ".join(text.split()))
    if not found:
        return None
    a, b = zone_for(found.group("a").strip()), zone_for(found.group("b").strip())
    return (found, a, b) if a and b else None


_UTILITY_MAX_WORDS = 40


def _heard(question: str) -> str:
    """The question as the utilities read it: as typed when it is a utility,
    else with its misspellings put right ("the time in westen australia",
    INBOX 837), when that makes it one."""
    if _kind_of(question) is not None:
        return question
    #: A utility is a short ask. Past this a paste is never one, and reading
    #: each of its words for a slip cost 0.5 s a pass (the route makes seven).
    if len(question.split()) > _UTILITY_MAX_WORDS:
        return question
    from tessellate.ai import composer_numbers, question_noise

    #: "in twenty-one days" is read as 21 (a number spelt in words, phrasing_1111).
    counted = composer_numbers.normalise(question)
    if counted != question and _kind_of(counted) is not None:
        return counted
    fixed = question_noise.repair(question)
    if fixed != question and _kind_of(fixed) is not None:
        return fixed
    #: One word a slip from a word a utility reads ("what tmie is it in
    #: japan", "concert 5 miles to km"), when that makes it one (O3). The
    #: patterns are anchored, so a real word is tried too; the weather words
    #: are not (`_WEATHER` is found anywhere), so they are not in the list.
    #: Three words at least: a bare "time" is the clock, so "home" or "Tom"
    #: alone would be read as it.
    words = len(question.split())
    if words < 3 or words > _UTILITY_MAX_WORDS:
        return question
    guided = question_noise.guided(question, lambda t: _kind_of(t) is not None, _utility_words(), real_to=None)
    return guided or question


def _utility_words() -> frozenset[str]:
    """The words the utilities read: their own trigger words, every unit and
    currency name the recogniser has."""
    if not _UTILITY_WORDS:
        words = set(
            "what whats time date day year month today now convert how many much far long heavy roll throw die dice "
            "flip toss coin heads tails pick choose random number between percent calculate "
            "translate until days".split()
        )
        words.update(n.lower() for n in [*UNITS, *_CURRENCY_NAMES] if n.isalpha() and len(n) >= 3)
        _UTILITY_WORDS.append(frozenset(words))
    return _UTILITY_WORDS[0]


_UTILITY_WORDS: list[frozenset[str]] = []


def kind_of(question: str) -> str | None:
    """Which utility `question` is, or None: the router's question, answered
    without working anything out."""
    return _kind_of_cached(question, web_on(), now_day())


#: The day is part of the key too (a date question reads it).
#: The web setting is part of the key: "search the web for ..." reads as a
#: question about the app only while it is off, and the person can flip it.
@text_memo.lru(128)
def _kind_of_cached(question: str, web: bool, today: date) -> str | None:
    return _kind_of(_heard(question))


def _kind_of(question: str) -> str | None:
    text = _clean(question)
    if not text:
        return None
    return utilities_decline.kind(text) or _calculation_kind(question, text) or _date_kind(text) or _other_kind(text)


def _calculation_kind(question: str, text: str) -> str | None:
    if _sum_of(question, text):
        return "sum"
    if _list_of(text):
        return "list"
    found = _function_kind(question, text)
    if found:
        return found
    if _MONTH_DAYS.match(text) and _MONTH_DAYS.match(text).group("month").lower()[:3] in MONTHS_SHORT_LOWER:
        return "month_days"
    if _BORN.match(text):
        return "age"
    if _clock_swap(text):
        return "clock_swap"
    if _is_percent(text):
        return "percent"
    if _is_clock(text):
        return "clock"
    if _is_conversion(text):
        return "units"
    if any(p.match(text) for p in _patterns("money")):
        return "currency"
    return None


def _is_percent(text: str) -> bool:
    """Whether the words are a share: "15% of 240", "25% off 80", "an 18% tip on 64" or "half of 90"."""
    return bool(_PERCENT.match(text) or _SHARE.match(text))


def _function_kind(question: str, text: str) -> str | None:
    """A root or a factorial: a function of one number."""
    if _ROOT.match(text) or _ROOT_SIGN.match(text):
        return "root"
    return "factorial" if _factorial_of(question) is not None else None


def _date_kind(text: str) -> str | None:
    asked = recognise_questions.days_question(text)
    if asked:
        #: "how many days until the dentist": the date is in a note, which
        #: the composer reads (`composer._until_note`).
        return "dates" if when_words.span(asked[1], now_day(), asked[0]) else "until_note"
    if _between(text, now_day()):
        return "dates"
    if recognise_questions.offset_question(text) or (_WEEKDAY_OF.match(text) and when_words.span(_WEEKDAY_OF.match(text).group("what"), now_day(), "future")):
        return "dates"
    aged = recognise_questions.age_question(text)
    if aged and when_words.span(aged, now_day(), "past"):
        return "dates"
    return None


def _generative(text: str) -> bool:
    """Whether `text` asks for something written: a verb, then a thing made.
    "give me a plan" is generative, "give me my schedule" and "make a note"
    are not (the article, and the notebook's own nouns, decide)."""
    return bool(_GENERATE.match(text) and not _A_JOKE.match(text) or _EXPLAIN_SIMPLY.match(text) or writing_acts.matches(text))


def _other_kind(text: str) -> str | None:
    if _DIE.match(text) or _COIN.match(text) or _PICK.match(text):
        return "chance"
    if _TRANSLATE.match(text):
        return "translate"
    if _generative(text):
        return "generate"
    if _web_capability(text):
        return "web"
    if _WEATHER.search(text) and not re.search(r"\b(?:my|notes?|wrote|mean(?:s|ing)?|difference|differ|explain)\b", text, re.I):
        return "weather"
    return None


# --- the time somewhere else (INBOX 801: "what's the time in western australia") ----

#: A place people name to the IANA zone that keeps its time. A city the zone
#: database names itself ("tokyo", "new york") needs no row: `zone_for` reads
#: the database's own city names. Rows are the regions, countries, states and
#: coasts it does not name, one zone each (a country with several takes its
#: capital's or its largest city's).
PLACE_ZONES: dict[str, str] = {
    "western australia": "Australia/Perth", "wa": "Australia/Perth", "south australia": "Australia/Adelaide",
    "northern territory": "Australia/Darwin", "queensland": "Australia/Brisbane", "qld": "Australia/Brisbane",
    "new south wales": "Australia/Sydney", "nsw": "Australia/Sydney", "victoria": "Australia/Melbourne",
    "tasmania": "Australia/Hobart", "canberra": "Australia/Sydney", "australia": "Australia/Sydney",
    "new zealand": "Pacific/Auckland", "nz": "Pacific/Auckland", "uk": "Europe/London",
    "united kingdom": "Europe/London", "england": "Europe/London", "britain": "Europe/London",
    "scotland": "Europe/London", "wales": "Europe/London", "ireland": "Europe/Dublin",
    "france": "Europe/Paris", "germany": "Europe/Berlin", "spain": "Europe/Madrid", "italy": "Europe/Rome",
    "netherlands": "Europe/Amsterdam", "holland": "Europe/Amsterdam", "portugal": "Europe/Lisbon",
    "greece": "Europe/Athens", "poland": "Europe/Warsaw", "sweden": "Europe/Stockholm", "norway": "Europe/Oslo",
    "switzerland": "Europe/Zurich", "russia": "Europe/Moscow", "turkey": "Europe/Istanbul",
    "egypt": "Africa/Cairo", "south africa": "Africa/Johannesburg", "nigeria": "Africa/Lagos", "kenya": "Africa/Nairobi",
    "uae": "Asia/Dubai", "india": "Asia/Kolkata", "delhi": "Asia/Kolkata", "new delhi": "Asia/Kolkata",
    "mumbai": "Asia/Kolkata", "bangalore": "Asia/Kolkata", "pakistan": "Asia/Karachi", "china": "Asia/Shanghai",
    "beijing": "Asia/Shanghai", "japan": "Asia/Tokyo", "korea": "Asia/Seoul", "south korea": "Asia/Seoul",
    "thailand": "Asia/Bangkok", "vietnam": "Asia/Ho_Chi_Minh", "indonesia": "Asia/Jakarta",
    "philippines": "Asia/Manila", "malaysia": "Asia/Kuala_Lumpur", "israel": "Asia/Jerusalem",
    "usa": "America/New_York", "us": "America/New_York", "america": "America/New_York",
    "united states": "America/New_York", "east coast": "America/New_York", "eastern time": "America/New_York",
    "washington dc": "America/New_York", "boston": "America/New_York", "miami": "America/New_York",
    "west coast": "America/Los_Angeles", "pacific time": "America/Los_Angeles", "california": "America/Los_Angeles",
    "la": "America/Los_Angeles", "san francisco": "America/Los_Angeles", "seattle": "America/Los_Angeles",
    "central time": "America/Chicago", "texas": "America/Chicago", "houston": "America/Chicago",
    "dallas": "America/Chicago", "mountain time": "America/Denver", "hawaii": "Pacific/Honolulu",
    "alaska": "America/Anchorage", "canada": "America/Toronto", "ontario": "America/Toronto",
    "british columbia": "America/Vancouver", "quebec": "America/Montreal", "mexico": "America/Mexico_City",
    "brazil": "America/Sao_Paulo", "argentina": "America/Argentina/Buenos_Aires", "buenos aires": "America/Argentina/Buenos_Aires",
    "chile": "America/Santiago", "peru": "America/Lima", "colombia": "America/Bogota",
    "utc": "UTC", "gmt": "UTC",
}

#: A country that keeps several mainland zones is answered with each, west to
#: east, rather than with its capital's alone (OPEN row 555: "the time in
#: Australia" said Sydney's, two hours out for Perth). A region the person
#: names ("western australia") keeps its one zone above.
SEVERAL_ZONES: dict[str, tuple[tuple[str, str], ...]] = {
    "australia": (("Perth", "Australia/Perth"), ("Adelaide", "Australia/Adelaide"),
                  ("Brisbane", "Australia/Brisbane"), ("Sydney", "Australia/Sydney")),
    "usa": (("Los Angeles", "America/Los_Angeles"), ("Denver", "America/Denver"),
            ("Chicago", "America/Chicago"), ("New York", "America/New_York")),
    "canada": (("Vancouver", "America/Vancouver"), ("Edmonton", "America/Edmonton"),
               ("Winnipeg", "America/Winnipeg"), ("Toronto", "America/Toronto"), ("Halifax", "America/Halifax")),
    "russia": (("Kaliningrad", "Europe/Kaliningrad"), ("Moscow", "Europe/Moscow"),
               ("Yekaterinburg", "Asia/Yekaterinburg"), ("Novosibirsk", "Asia/Novosibirsk"),
               ("Vladivostok", "Asia/Vladivostok")),
    "brazil": (("Manaus", "America/Manaus"), ("Sao Paulo", "America/Sao_Paulo")),
    "indonesia": (("Jakarta", "Asia/Jakarta"), ("Makassar", "Asia/Makassar"), ("Jayapura", "Asia/Jayapura")),
    "mexico": (("Tijuana", "America/Tijuana"), ("Mexico City", "America/Mexico_City"), ("Cancun", "America/Cancun")),
}
for _alias in ("us", "america", "united states", "united states of america"):
    SEVERAL_ZONES[_alias] = SEVERAL_ZONES["usa"]

_CLOCK_IN = lazy_compile(
    r"^(?:(?:(?:and|so) )?(?:what|how) about )?"
    r"(?:what(?:'s| is) the (?:current )?time|what time is it|whats the time|(?:the |current )?time)"
    r"(?: now| right now)? (?:in|at|over in) (?:the )?(?P<place>[a-z][a-z .'-]{1,40}?)(?: now| right now)?$",
    re.I,
)


#: The places the Units tab offers for a time-zone conversion; each is read by `zone_for` (tests/test_convert_zones_1617.py).
CONVERT_PLACES = (
    "London", "Dublin", "Lisbon", "Paris", "Berlin", "Madrid", "Rome", "Athens", "Cairo", "Lagos", "Nairobi",
    "Johannesburg", "Dubai", "Mumbai", "Bangkok", "Singapore", "Hong Kong", "Beijing", "Seoul", "Tokyo",
    "Perth", "Sydney", "Auckland", "Honolulu", "Los Angeles", "Denver", "Chicago", "New York", "Toronto",
    "Mexico City", "Sao Paulo", "Reykjavik",
)


@functools.lru_cache(maxsize=1)
def _zone_cities() -> dict[str, str]:
    """The zone database's own city names ("new york") to their zones; read
    once, since `available_timezones` walks the disk on every call."""
    from zoneinfo import available_timezones

    try:
        zones = available_timezones()
    except Exception:  # noqa: BLE001  # no zone database: only the table's places are read
        logging.getLogger(__name__).debug("_zone_cities: no zone database: only the table's places are read", exc_info=True)
        return {}
    return {z.rsplit("/", 1)[-1].replace("_", " ").lower(): z for z in sorted(zones) if "/" in z}


def place_name_for(place: str) -> str | None:
    """The name `zone_for` reads a place as: the table's or the zone
    database's own spelling, or the nearest one to a misspelling
    ("westen australia" is "western australia"), or None."""
    raw = " ".join(str(place or "").replace(".", "").split())
    key = raw.lower()
    if key in PLACE_ZONES or key in _zone_cities():
        return key
    if "/" in raw and raw in _zone_cities().values():
        return raw
    #: A misspelling is read only for a name of five letters or more, and only
    #: within one edit (two from nine letters; a swapped pair is one), so "wz"
    #: or "cat" never becomes a zone. A tie goes to the table, read first.
    #: Four letters only as a five-letter name with one letter dropped ("jaan"
    #: is japan, O3's slip test): never a change or an added letter.
    return _nearest_place(key) if len(key) >= 4 else None


def _nearest_place(key: str) -> str | None:
    """The place name `key` is a misspelling of, within its allowance."""
    allowed = 2 if len(key) >= 9 else 1
    best = None
    for name in (*PLACE_ZONES, *_zone_cities()):
        if len(name) < 5 or abs(len(name) - len(key)) > allowed or (len(key) == 4 and len(name) != 5):
            continue
        cost = _edits(key, name)
        if cost <= allowed and (best is None or cost < best[0]):
            best = (cost, name)
    return best[1] if best else None


def _edits(a: str, b: str) -> int:
    """Edits between two names: insert, delete, change, or swap two letters."""
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        row = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            row[j] = min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
            if prev2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                row[j] = min(row[j], prev2[j - 2] + 1)
        prev2, prev = prev, row
    return prev[-1]


def zone_for(place: str) -> str | None:
    """The IANA zone for a place's name ("western australia", "Tokyo",
    "Europe/Paris", "westen australia"), or None."""
    name = place_name_for(place)
    if name is None:
        return None
    return PLACE_ZONES.get(name) or _zone_cities().get(name) or name


#: "what time is it in am/pm", "the time in 12 hour": the clock in the
#: 12-hour form (the owner, 2026-10-12: it could only say 18:53).
_TWELVE = lazy_compile(r"(?: (?:in|as|with|using))? (?:am ?/ ?pm|am ?pm|a\.m\.?/p\.m\.?|12-?h(?:ou)?r?(?: (?:time|clock|format))?)$", re.I)


def _twelve(text: str) -> tuple[str, bool]:
    #: Whitespace is collapsed first (linear) and the pattern uses single
    #: spaces, so there is no run of `\s` for it to backtrack over (CodeQL
    #: flagged the first form as a polynomial regular expression).
    squeezed = " ".join(text[:300].split())
    stripped = _TWELVE.sub("", squeezed)
    return stripped, stripped != squeezed


def _hm(moment: datetime, twelve: bool) -> str:
    return f"{moment.hour % 12 or 12}:{moment:%M} {'am' if moment.hour < 12 else 'pm'}" if twelve else f"{moment:%H:%M}"


def _is_clock(text: str) -> bool:
    text, _ = _twelve(text)
    if _CLOCK.match(text) or _TODAY.match(text) or _YEAR.match(text) or recognise.neighbour_day(text):
        return True
    match = _CLOCK_IN.match(text)
    return bool(match and zone_for(match.group("place")))


def _place_said(place: str) -> str:
    """"western australia" as "Western Australia", "wa" as "WA"."""
    words = place.split()
    return " ".join(w.upper() if len(words) == 1 and len(w) <= 3 else w[:1].upper() + w[1:] for w in words)


def _zone_said(there: datetime) -> str:
    """"AWST, UTC+8", "IST, UTC+5:30"; a zone with no letters of its own
    ("+04") is its offset alone."""
    offset = there.strftime("%z")
    hours, minutes = int(offset[1:3]), offset[3:]
    utc = "UTC" if offset[1:] == "0000" else f"UTC{offset[0]}{hours}{'' if minutes == '00' else ':' + minutes}"
    name = there.strftime("%Z")
    return utc if not name or name[0] in "+-" or name == "UTC" else f"{name}, {utc}"


def _where(place: str, zone: str) -> str:
    """The place as asked, with the city its clock is read from when that
    is not the same name ("Perth, Western Australia"; "Tokyo")."""
    said = _place_said(place)
    city = zone.rsplit("/", 1)[-1].replace("_", " ")
    return said if city.lower() in said.lower() or "/" not in zone else f"{city}, {said}"


def _other_day(there: datetime, now: datetime) -> str:
    here = now.date() if not now.tzinfo else now.astimezone().date()
    return "" if there.date() == here else f" on {_day_words(there.date())}"


def _clock(text: str, now: datetime) -> list[tuple]:
    text, twelve = _twelve(text)
    match = _CLOCK_IN.match(text)
    if match:
        from zoneinfo import ZoneInfo

        place = match.group("place").strip()
        several = SEVERAL_ZONES.get(" ".join(place.replace(".", "").lower().split()))
        if several:
            base = clock.on_users_zone(now).astimezone(timezone.utc)
            times = ", ".join(f"{_hm(base.astimezone(ZoneInfo(z)), twelve)} in {city}" for city, z in several)
            return [("computed", f"{_place_said(place)} has several time zones. It is {times}."),
                    ("computed", "\nRead from this computer's clock; name a state or city for one of them.")]
        place = place_name_for(place) or place
        zone = zone_for(place)
        there = clock.on_users_zone(now).astimezone(ZoneInfo(zone))
        return [("computed", f"It's {_hm(there, twelve)}{_other_day(there, now)} in {_where(place, zone)} ({_zone_said(there)})."),
                ("computed", f"\nRead as {zone}, from this computer's clock.")]
    if _CLOCK.match(text):
        return [("computed", f"It is {_hm(now, twelve)} on {_day_words(now.date())}."), _CLOCK_READ]
    if _YEAR.match(text):
        return [("computed", f"It is {MONTHS[now.month - 1]} {now.year}."), _CLOCK_READ]
    word = recognise.neighbour_day(text)
    if word:
        day = now.date() + timedelta(days=1 if word == "tomorrow" else -1)
        return [("computed", f"{word.capitalize()} is {_day_words(day)}."), _CLOCK_READ]
    return [("computed", f"Today is {_day_words(now.date())}."), _CLOCK_READ]


# --- asking whether the web can be searched (INBOX 801 and 808) -----------------------

_WEB_ASK = lazy_compile(
    r"\b(?:search|look (?:it |things )?up|google|browse|use|access|go)\b.*\b(?:the web|online|the internet|internet)\b|\bweb search\b",
    re.I,
)
_WEB_FILLER = lazy_compile(
    r"\b(?:can|could|would|will|do|does|are|is|you|u|please|search|look|up|it|things|stuff|google|browse|use|"
    r"access|go|on|in|the|web|online|internet|have|has|a|able|to|for|me|there|turned)\b|[?.!,]",
    re.I,
)


def web_on() -> bool:
    """The person's web search setting; off when there is none to read."""
    #: Read only when the app has loaded it: the composer runs without the
    #: database layer (`tests/test_question_noise.py`), and there it is off.
    deps = sys.modules.get("tessellate.core.deps")
    if deps is None:
        return False
    config = deps.peek_config()
    try:
        return bool(config and config.get_preference("web_search_enabled", False))
    except Exception:  # noqa: BLE001  # no readable setting yet: off
        logging.getLogger(__name__).debug("web_on: no readable setting yet: off", exc_info=True)
        return False


def _web_capability(text: str) -> bool:
    """"can you search the web?" is a question about the app, answered
    plainly, never a notes search for the word "web" (INBOX 801, 808); with
    web search off, so is any request to search the web."""
    if not _WEB_ASK.search(text):
        return False
    return not _WEB_FILLER.sub(" ", text).split() or not web_on()


#: Decision 54: a computed sentence always says how the question was read.
#: A sum says its expression as the sentence's subject ("12 * 7 is 84."),
#: which is its reading; everything else carries a "Read as" line.
_CLOCK_READ = ("computed", "\nRead as this computer's clock.")


class _Ask(NamedTuple):
    """One utility question as `answer` has cleaned it, for the per-kind answerers."""

    question: str
    text: str
    now: datetime
    salt: str


def _answer_sum(ask: _Ask) -> list[tuple]:
    expr = _sum_of(ask.question, ask.text)
    if refused := arithmetic.refusal(expr):
        return [("phrase", f"utility_sum_refused_{refused}")]
    value = arithmetic.spoken(arithmetic.evaluate(expr))
    read = " ".join(expr.replace("*", " × ").replace("/", " ÷ ").replace("^", " to the power of ").replace("%", " mod ").split())
    said = [("computed", f"{expr.strip()} is {value}.")]
    #: A sum typed in symbols is its own reading; one said in words is shown as read.
    return said if arithmetic.sum_in(ask.question) or arithmetic.sum_in(ask.text) else [*said, ("computed", f"\nRead as {read}.")]


def _answer_root(ask: _Ask) -> list[tuple] | None:
    sign = _ROOT_SIGN.match(ask.text)
    which, raw = (("square" if sign.group(1).lower() in {"sqrt", "√"} else "cube"), sign.group(2)) if sign else _ROOT.match(ask.text).groups()
    number = float(raw)
    if which.lower() == "square" and number < 0:
        return None
    value = abs(number) ** (1 / 2 if which.lower() == "square" else 1 / 3) * (-1 if number < 0 else 1)
    return [("computed", f"The {which.lower()} root of {raw} is {_said(value)}."), ("computed", f"\nRead as the {which.lower()} root of {raw}.")]


def _factorial_of(question: str) -> int | None:
    found = _FACTORIAL.match(" ".join(str(question or "").replace("?", " ").split()).strip(" ."))
    n = int(found.group(1) or found.group(2)) if found else None
    return n if n is not None and n <= _FACTORIAL_MAX else None


def _answer_factorial(ask: _Ask) -> list[tuple]:
    n = _factorial_of(ask.question)
    return [("computed", f"{n}! is {arithmetic.spoken(math.factorial(n))}."), ("computed", f"\nRead as {n} factorial.")]


def _answer_age(ask: _Ask) -> list[tuple] | None:
    now = ask.now
    year = int(_BORN.match(ask.text).group("year"))
    if not 1900 <= year <= now.year:
        return None
    age = now.year - year
    return [("computed", f"{age} this year, or {age - 1} until their birthday."), ("computed", f"\nRead as the years from {year} to {now.year}.")]


def _answer_percent(ask: _Ask) -> list[tuple]:
    said = _SHARE.match(ask.text)
    if said:
        name, whole = said.group(1).lower(), said.group(2)
        top, bottom = _SHARES[name]
        worked = arithmetic.evaluate(f"{whole.replace(',', '')} * {top} / {bottom}")
        return [("computed", f"{name[0].upper()}{name[1:]} of {whole} is {arithmetic.spoken(worked)}."),
                ("computed", f"\nRead as {whole} times {top}, divided by {bottom}.")]
    share, how, whole = _PERCENT.match(ask.text).groups()
    plain = whole.replace(",", "")
    worked = arithmetic.evaluate(f"{share} / 100 * {plain}")
    if how.lower() == "off":
        left = arithmetic.evaluate(f"{plain} - {share} / 100 * {plain}")
        return [("computed", f"{share}% off {whole} is {arithmetic.spoken(left)}, a saving of {arithmetic.spoken(worked)}."),
                ("computed", f"\nRead as {whole} less {share} hundredths of it.")]
    if how.lower().startswith("tip"):
        total = arithmetic.evaluate(f"{plain} + {share} / 100 * {plain}")
        return [("computed", f"A {share}% tip on {whole} is {arithmetic.spoken(worked)}, {arithmetic.spoken(total)} in all."),
                ("computed", f"\nRead as {share} hundredths of {whole}, added to it.")]
    return [("computed", f"{share}% of {whole} is {arithmetic.spoken(worked)}."),
            ("computed", f"\nRead as {share} hundredths of {whole}.")]


def _answer_chance(ask: _Ask) -> list[tuple] | None:
    text, salt = ask.text, ask.salt
    match = _PICK.match(text)
    if match:
        low, high = sorted((int(match.group(1)), int(match.group(2))))
        return [("computed", f"{_salted(salt, text, low, high)}."), ("computed", f"\nRead as a whole number from {low} to {high}, picked at random.")]
    if _COIN.match(text):
        return [("computed", f"{'Heads' if _salted(salt, text, 0, 1) else 'Tails'}."), ("computed", "\nRead as one coin toss, picked at random.")]
    match = _DIE.match(text)
    count = int(match.group(1) or 1) if match.group(2) else 1
    sides = int(match.group(2) or 6)
    if not (1 <= count <= 10 and 2 <= sides <= 100):
        return None
    rolls = [_salted(f"{salt}:{i}", text, 1, sides) for i in range(count)]
    said = f"You rolled {rolls[0]}." if count == 1 else f"You rolled {', '.join(map(str, rolls))}: {sum(rolls)} in all."
    dice = "one roll" if count == 1 else f"{count} rolls"
    return [("computed", said), ("computed", f"\nRead as {dice} of a {sides}-sided die, picked at random.")]


#: Each utility kind to what answers it; a kind not listed is the weather.
_ANSWERERS = {
    "sum": _answer_sum,
    "list": lambda ask: _list_answer(*_list_of(ask.text)),
    "root": _answer_root,
    "factorial": _answer_factorial,
    "month_days": lambda ask: _month_days(_MONTH_DAYS.match(ask.text), ask.now),
    "age": _answer_age,
    "clock_swap": lambda ask: _swap_answer(*_clock_swap(ask.text), ask.now),
    "percent": _answer_percent,
    "clock": lambda ask: _clock(ask.text, ask.now),
    "units": lambda ask: _convert(ask.text),
    "currency": lambda ask: _currency(ask.text),
    "dates": lambda ask: _between_answer(*b) if (b := _between(ask.text, ask.now.date())) else _dates(ask.text, ask.now),
    "chance": _answer_chance,
    "translate": lambda ask: [("phrase", "utility_translate")],
    "generate": lambda ask: [("phrase", "utility_generate")],
    "web": lambda ask: [("phrase", "utility_web_on" if web_on() else "utility_web_off")],
}


def answer(question: str, now: datetime | None = None, salt: str = "") -> list[tuple] | None:
    """The parts of a utility answer to `question`, or None."""
    question = _heard(question)
    kind = _kind_of(question)
    if kind is None or kind == "until_note":
        return None
    ask = _Ask(question, _clean(question), now or clock.wall(), salt)
    answerer = _ANSWERERS.get(kind) or utilities_decline.ANSWERERS.get(kind)
    return answerer(ask) if answerer else [("phrase", "utility_weather")]


def _list_answer(what: str, values: list[float]) -> list[tuple]:
    import statistics

    worked = {
        "mean": statistics.fmean, "median": statistics.median, "sum": sum,
        "largest": max, "smallest": min, "range": lambda v: max(v) - min(v),
    }[what](values)
    listed = ", ".join(_said(v) for v in values)
    name = {"mean": "average", "sum": "total"}.get(what, what)
    return [("computed", f"The {name} of {listed} is {_said(worked)}."),
            ("computed", f"\nRead as the {what} of {len(values)} numbers{', added and divided by ' + str(len(values)) if what == 'mean' else ''}.")]


def _month_days(found: re.Match, now: datetime) -> list[tuple] | None:
    import calendar

    month = next(i for i, m in enumerate(MONTHS, 1) if m[:3].lower() == found.group("month").lower()[:3])
    year = int(found.group("year") or now.year)
    days = calendar.monthrange(year, month)[1]
    return [("computed", f"{MONTHS[month - 1]} {year} has {days} days."), ("computed", f"\nRead as the days in {MONTHS[month - 1]} {year}{', a leap year' if calendar.isleap(year) and month == 2 else ''}.")]


def _swap_answer(found: re.Match, a: str, b: str, now: datetime) -> list[tuple] | None:
    from zoneinfo import ZoneInfo

    raw = found.group("time").lower().replace(" ", "")
    clock = re.match(r"(\d{1,2})(?::(\d{2}))?(am|pm)?$", raw)
    if raw in ("noon", "midnight"):
        hour, minute = (12 if raw == "noon" else 0), 0
    elif clock:
        hour, minute = int(clock.group(1)), int(clock.group(2) or 0)
        if clock.group(3) == "pm" and hour < 12:
            hour += 12
        if clock.group(3) == "am" and hour == 12:
            hour = 0
    else:
        return None
    if hour > 23 or minute > 59:
        return None
    there = datetime(now.year, now.month, now.day, hour, minute, tzinfo=ZoneInfo(a))
    here = there.astimezone(ZoneInfo(b))
    day = "" if here.date() == there.date() else (" the next day" if here.date() > there.date() else " the day before")
    first, second = _place_said(found.group("a").strip()), _place_said(found.group("b").strip())
    return [("computed", f"{there:%H:%M} in {first} is {here:%H:%M}{day} in {second}."),
            ("computed", f"\nRead as {there:%H:%M} today in {a} ({there:%Z}), in {b} ({here:%Z}).")]


# --- a text's counts and outline (CHAT_PLAN section 2, the documents row) -------------
# One module for what the editor, the note composer, the Library's Contents index and the agent say about a text's size
# and shape. The browser's twins are `textCounts` (settings-wiring.js) and `docScanHeadings` (documents.js);
# `tests/test_text_utilities.py` holds all three to `wc` and to each other.
#: Words a minute for "reading time": the rate the editor has always used.
READING_WPM = 220
_ATX = lazy_compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
_SETEXT = lazy_compile(r"^\s*(=+|-{2,})\s*$")
_NOT_PARAGRAPH = lazy_compile(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\|)")


def counts(text: str) -> dict:
    """Words, characters and lines as `wc -w`, `wc -m` and `wc -l` count them
    (a word is a run of non-space, a character a code point, a line a
    newline), and the reading time in minutes."""
    text = str(text or "")
    words = cjk.word_count(text)
    return {
        "words": words,
        "chars": len(text),
        "lines": text.count("\n"),
        "minutes": words / READING_WPM,
        "read": reading_time(words),
    }


def reading_time(words: int) -> str:
    """How the app says a reading time: "under a min", "4 min read", "1.5h read"."""
    if not words:
        return ""
    minutes = words / READING_WPM
    if minutes < 1:
        return "under a min"
    if minutes < 60:
        return f"{round(minutes)} min read"
    return f"{minutes / 60:.1f}h read"


def _heading_at(lines: list[str], index: int, found: list[dict], max_level: int) -> dict | None:
    """The heading the line at `index` closes or is, or None: a `#` line, or the
    `===`/`---` underline of a paragraph line above it."""
    line = lines[index]
    match = _ATX.match(line)
    if match:
        if match.group(2).strip() and len(match.group(1)) <= max_level:
            return {"line": index, "level": len(match.group(1)), "text": match.group(2).strip()[:200]}
        return None
    if index and _SETEXT.match(line):
        above = lines[index - 1]
        if above.strip() and not _NOT_PARAGRAPH.match(above) and not (found and found[-1]["line"] == index - 1):
            return {"line": index - 1, "level": 1 if line.strip()[0] == "=" else 2, "text": above.strip()[:200]}
    return None


def _properties_end(lines: list[str]) -> int:
    """How many lines the properties block at the top takes, its closing `---` included; 0 with no whole block."""
    fence = [i for i, line in enumerate(lines) if line.rstrip(" \t\r") == "---"] if lines[0].startswith("---") else []
    return fence[1] + 1 if len(fence) > 1 and fence[0] == 0 else 0


def outline(text: str, max_level: int = 6, limit: int | None = None) -> list[dict]:
    """`{line, level, text}` for each heading, `line` zero-based: `#` headings
    to `max_level`, and the underlined (setext) form, as the editor draws
    them; a `#` inside a fenced block is code, not a heading, and the
    properties block at the top (`---` to `---`) is not text at all."""
    found: list[dict] = []
    fenced = False
    lines = str(text or "").split("\n")
    skip = _properties_end(lines)
    for index, line in enumerate(lines[skip:], skip):
        if line.strip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and (heading := _heading_at(lines, index, found, max_level)):
            found.append(heading)
        if limit and len(found) >= limit:
            break
    return found
