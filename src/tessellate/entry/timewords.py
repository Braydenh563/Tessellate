"""What "yesterday" meant, on the day it was written (roadmap §10A).

Notes are full of relative time, "tomorrow", "last week", "in three days" , 
and every one of those phrases is correct when it is typed and misleading
forever afterwards. Nothing recorded what they resolved to, so a note saying
"the deadline is next Friday" is unanswerable a month later, and the AI
answering questions about it can only guess.

This resolves them at capture and stores the answer alongside the note.

**Deliberately deterministic.** `ai/reminder_parser.py` asks the model to do
the same job for a reminder, and that is the right trade there: one reminder,
typed on purpose, worth a model call. This runs on *every* note that is saved,
including when Ollama is off, the app's second design principle, so it is
regular expressions and arithmetic, and nothing here can make a save fail or
slow.

The reference clock is the user's, not the server's. "Tonight" resolved
against UTC on a machine in Brisbane is the wrong night, which is exactly the
bug the reminder columns were fixed for.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from itertools import islice

from tessellate.core.calendar_words import WEEKDAY_NUMBERS, without_link_names
from tessellate.core.lazyre import lazy_compile
from tessellate.core.bare_hours import heard_in, hour24

# How exact the phrase was. A note saying "last week" did not mean a day, and
# showing it as one would be inventing precision the writer did not use.
DAY = "day"
WEEK = "week"
MONTH = "month"
YEAR = "year"
# A day with a clock said beside it: "on Friday at 3pm" (audit 2026-10-05,
# UX-02). Before, the 3pm was dropped and the day stored as a midnight that a
# browser west of UTC then drew on the evening before.
MINUTE = "minute"
#: A written range ("3 to 7 March"): `at` is its first day, `until` its last
#: (TIMELINE_PLAN decision 13). The row still sits on the first day.
RANGE = "range"

MAX_MENTIONS = 8  # a note is not a calendar; this only guards runaway text

_NUMBER_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "couple of": 2, "few": 3,
}

_UNIT_DAYS = {"day": 1, "week": 7, "fortnight": 14}


@dataclass(frozen=True)
class Mention:
    """One phrase, and the date it meant when it was written."""

    phrase: str
    at: date
    precision: str
    #: The clock said beside a day phrase, as written (the writer's own wall
    #: clock, no zone): set only with precision MINUTE.
    time: time | None = None
    #: The last day of a RANGE; None for every other precision.
    until: date | None = None


def _week_first() -> int:
    """The person's first day of the week (0 Monday) from the settings the app
    has loaded (`config.week_first_day`); Monday with none (a unit test)."""
    import sys

    from tessellate.core import config

    deps = sys.modules.get("tessellate.core.deps")
    loaded = deps.peek_config() if deps else None
    return config.week_first_day(loaded) if loaded is not None else 0


def _monday(day: date) -> date:
    """The first day of `day`'s week: Monday unless Settings say otherwise."""
    return day - timedelta(days=(day.weekday() - _week_first()) % 7)


def _add_months(day: date, months: int) -> date:
    """Month arithmetic without a dependency. The 31st of a short month lands
    on its last day rather than overflowing into the next one."""
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    last = [31, 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    return date(year, month, min(day.day, last))


def _count(word: str) -> int | None:
    word = word.strip().lower()
    if word.isdigit():
        return int(word)
    return _NUMBER_WORDS.get(word)


_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "october": 10,
    "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MONTH_PATTERN = "|".join(sorted(_MONTHS, key=len, reverse=True))
#: A weekday said before a date ("Friday 16 October") is part of the phrase,
#: so the date, not "on friday", is what the note is about.
_WEEKDAY_BEFORE = r"(?:(?:" + "|".join(sorted(WEEKDAY_NUMBERS, key=len, reverse=True)) + r")\.?,?\s+)?"


def _written_date(year: str | None, month: int, day: int, today: date):
    """A date the note spells out. Without a year it is the occurrence
    nearest the day it was written: "3 March" typed in July is next March."""
    if year:
        return date(int(year), month, day), DAY
    nearest = min(
        (date(today.year + shift, month, day) for shift in (-1, 0, 1)),
        key=lambda candidate: abs((candidate - today).days),
    )
    return nearest, DAY


_ORD = r"(?:st|nd|rd|th)?"
_TO = r"\s*(?:-|–|to|until|till|through)\s*"
_YEAR = r"(?:,?\s+(\d{4})\b)?"


def _span(first: date, last: date):
    """A range only when it runs forwards and stays under a year; anything
    else is two numbers next to a month, not a span."""
    if not first < last or (last - first).days > 366:
        return None
    return first, RANGE, last


def _range_in_month(day1: str, day2: str, month: str, year: str | None, today: date):
    """"3 to 7 March": both days in the month, the year the first one takes."""
    first, _ = _written_date(year, _MONTHS[month.lower()], int(day1), today)
    return _span(first, first.replace(day=int(day2)))


def _range_across(m, t):
    """"30 December 2030 to 2 January 2031", "28 July until 2 August"."""
    first, _ = _written_date(m.group(3), _MONTHS[m.group(2).lower()], int(m.group(1)), t)
    last_month, last_year = _MONTHS[m.group(5).lower()], m.group(6)
    last = date(int(last_year), last_month, int(m.group(4))) if last_year else date(first.year, last_month, int(m.group(4)))
    if not last_year and last < first:
        last = last.replace(year=first.year + 1)
    return _span(first, last)


def _day_of_month(m, t):
    shift = {"last": -1, "next": 1, "this": 0}[m.group(2).lower()]
    month = _add_months(t.replace(day=1), shift)
    return date(month.year, month.month, int(m.group(1))), DAY


def _month_to_come(month: int, today: date) -> date:
    return date(today.year + (month <= today.month), month, 1)


def _weekday_late(m, t):
    return _weekday(m, t)


# Every pattern gets the match and "today" and returns (date, precision).
# Order matters: the longer phrase has to be tried before the shorter one it
# contains, or "the day after tomorrow" resolves as "tomorrow".
_RULES: list[tuple[str, object]] = [
    # A date written out ("2026-10-25", "Friday 16 October 2026", "Oct 3rd"):
    # first, so the weekday inside it is never read as "on friday".
    (r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])",
     lambda m, t: (date(int(m.group(1)), int(m.group(2)), int(m.group(3))), DAY)),
    # A range, before the single dates it contains (decision 13).
    (r"\b(?:from\s+)?(\d{1,2})" + _ORD + r"\s+(?:of\s+)?(" + _MONTH_PATTERN + r")\b\.?" + _YEAR + _TO
     + r"(\d{1,2})" + _ORD + r"\s+(?:of\s+)?(" + _MONTH_PATTERN + r")\b\.?" + _YEAR, _range_across),
    (r"\b(?:from\s+)?(\d{1,2})" + _ORD + _TO + r"(\d{1,2})" + _ORD + r"\s+(?:of\s+)?(" + _MONTH_PATTERN + r")\b\.?" + _YEAR,
     lambda m, t: _range_in_month(m.group(1), m.group(2), m.group(3), m.group(4), t)),
    (r"\b(" + _MONTH_PATTERN + r")\b\.?\s+(\d{1,2})" + _ORD + _TO + r"(\d{1,2})" + _ORD + r"\b" + _YEAR,
     lambda m, t: _range_in_month(m.group(2), m.group(3), m.group(1), m.group(4), t)),
    (_WEEKDAY_BEFORE + r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_PATTERN + r")\b\.?(?:,?\s+(\d{4})\b)?",
     lambda m, t: _written_date(m.group(3), _MONTHS[m.group(2).lower()], int(m.group(1)), t)),
    (_WEEKDAY_BEFORE + r"\b(" + _MONTH_PATTERN + r")\b\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)(?:,?\s+(\d{4})\b)?",
     lambda m, t: _written_date(m.group(3), _MONTHS[m.group(1).lower()], int(m.group(2)), t)),
    #: "due December 2027": a month with its year, before the "due in March" rule reads the year after as next year.
    (r"\b(" + _MONTH_PATTERN + r")\b\.?,?\s+((?:19|20)\d\d)(?![\d-])", lambda m, t: (date(int(m.group(2)), _MONTHS[m.group(1).lower()], 1), MONTH)),
    (r"the day after tomorrow", lambda m, t: (t + timedelta(days=2), DAY)),
    (r"the day before yesterday", lambda m, t: (t - timedelta(days=2), DAY)),
    (r"tomorrow(?: morning| afternoon| evening| night)?",
     lambda m, t: (t + timedelta(days=1), DAY)),
    (r"yesterday(?: morning| afternoon| evening)?",
     lambda m, t: (t - timedelta(days=1), DAY)),
    (r"last night", lambda m, t: (t - timedelta(days=1), DAY)),
    (r"(?:today|tonight|this (?:morning|afternoon|evening))",
     lambda m, t: (t, DAY)),
    (r"last week\b", lambda m, t: (_monday(t) - timedelta(days=7), WEEK)),
    (r"next week\b", lambda m, t: (_monday(t) + timedelta(days=7), WEEK)),
    (r"this week\b", lambda m, t: (_monday(t), WEEK)),
    #: "the 14th of next month": that day, not the month (audit 1031 N8).
    (r"the (\d{1,2})(?:st|nd|rd|th)(?: day)? of (last|next|this) month",
     _day_of_month),
    (r"last month", lambda m, t: (_add_months(t, -1), MONTH)),
    (r"next month", lambda m, t: (_add_months(t, 1), MONTH)),
    (r"this month", lambda m, t: (t, MONTH)),
    (r"last year", lambda m, t: (date(t.year - 1, t.month, 1), YEAR)),
    (r"next year", lambda m, t: (date(t.year + 1, t.month, 1), YEAR)),
    # "in three days", "in 2 weeks", "in a fortnight"
    (r"in (\d{1,3}|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
     r"eleven|twelve|few|couple of) (day|week|fortnight)s?",
     lambda m, t: _offset(m, t, forward=True)),
    (r"in (\d{1,3}|a|an|one|two|three|four|five|six|seven|eight|nine|ten|"
     r"eleven|twelve|few|couple of) months?",
     lambda m, t: (_add_months(t, _count(m.group(1)) or 0), MONTH)),
    # "service it again in a year", "in 10 years' time"; not "in three years of trying". A month exact, as those are.
    (r"\bin (\d{1,2}|a|one|two|three|four|five|six|seven|eight|nine|ten) years?\b(?! of\b)",
     lambda m, t: (_add_months(t, 12 * _count(m.group(1))), MONTH)),
    # "three days ago", "a week ago"
    (r"(\d{1,3}|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
     r"twelve|few|couple of) (day|week|fortnight)s? ago",
     lambda m, t: _offset(m, t, forward=False)),
    (r"(\d{1,3}|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
     r"twelve|few|couple of) months? ago",
     lambda m, t: (_add_months(t, -(_count(m.group(1)) or 0)), MONTH)),
    (r"(\d{1,2}|a|one|two|three|four|five|six|seven|eight|nine|ten) years? ago",
     lambda m, t: (_add_months(t, -12 * _count(m.group(1))), MONTH)),
    # "last friday", "next tues", "this monday", "on wednesday"
    # The lambda is NOT redundant, though CodeQL's `py/unnecessary-lambda`
    # says so (#47) and the suggested `_weekday` is a NameError: this table is
    # built at import time and `_weekday` is defined below it. The wrapper
    # defers the lookup to call time, which is the only reason the module
    # imports at all. Checked by replacing it and watching the suite fail.
    (r"(last|next|this|on) (" + "|".join(WEEKDAY_NUMBERS) + r")\b", _weekday_late),
    # A deadline ("by Wednesday"), and a day with its clock ("dentist Thursday 10am"): whole names only for that one,
    # "we sat at 3 tables" is no Saturday.
    (r"\b(by|before|until|till) (" + "|".join(WEEKDAY_NUMBERS) + r")\b", _weekday_late),
    (r"\b()(" + "|".join(name for name in WEEKDAY_NUMBERS if name.endswith("day")) + r")(?=,? (?:(?:at|@) ?)?\d{1,2}(?::\d\d| ?[ap]m\b)| at \d)",
     _weekday_late),
    # "MOT due in March", "next March": a month to come. A bare "in March" may be the last one, so it stays unread.
    (r"\b(?:(?:due|expires?|expiring|renews?|ends?|starts?|begins?|opens?) in|next) (" + _MONTH_PATTERN + r")\b(?! (?:be|not|have|need|also|seem)\b)",
     lambda m, t: (_month_to_come(_MONTHS[m.group(1).lower()], t), MONTH)),
]

_COMPILED = [(lazy_compile(pattern, re.IGNORECASE), resolve) for pattern, resolve in _RULES]
#: The same patterns as written (all lower case), to scan lower-cased text with: ignoring case cost more than twice
#: as long on a long note (L-general-2320, 0.44 s of 450,000 characters).
_SCAN = {pattern: lazy_compile(pattern) for pattern, _ in _RULES}


def _matches(pattern: re.Pattern, text: str, lowered: str | None):
    """`pattern.finditer(text)`, found in `lowered` and read from `text` where it can be (same length, so same places)."""
    if lowered is None:
        yield from pattern.finditer(text)
        return
    for found in _SCAN[pattern.pattern].finditer(lowered):
        if match := pattern.match(text, found.start()):
            yield match


def _offset(match: re.Match, today: date, forward: bool):
    count = _count(match.group(1))
    if count is None:
        return None
    days = count * _UNIT_DAYS[match.group(2).lower()]
    return (today + timedelta(days=days if forward else -days), DAY)


#: A clear past verb (not the ambiguous got, made, booked, paid, bought, was) before a weekday says the day happened ("finished my
#: final assignment on friday"): the weekday is the latest one on or before
#: the note's day, never the coming one (INBOX 1665 e: "Mentions 6 Nov" on a
#: note written 3 Nov). A future word in the same sentence (will, due, need
#: to) wins: "I have to hand it in on friday" is ahead.
_PAST_WORD = lazy_compile(
    r"\b(?:finished|completed|missed|submitted|handed|had|went|saw|met|came|left|ran|took|"
    r"played|wrote|passed|failed|done|ate|slept|worked|visited|attended|"
    r"lost|won|found|caught|spent|woke|heard|felt)\b",
    re.IGNORECASE,
)
_FUTURE_WORD = lazy_compile(
    r"\b(?:will|won't|going to|gonna|need to|needs to|have to|has to|must|should|due|deadline|plan to|planning|"
    r"would|is|are|starts|begins|want to|wanna|hope to|supposed to|scheduled|booked for|by|before|until|next|upcoming|can't wait)\b|'ll\b",
    re.IGNORECASE,
)


#: How far back a sentence is read, in characters.
SENTENCE_BACK = 400


def _happened(match: re.Match, after: bool = False) -> bool:
    """Whether the sentence the weekday sits in says it already happened; `after` reads its words past the day as well
    ("Thursday 10am we met")."""
    #: The words just before it: read from the start each time, a page of weekdays with no full stop took 30 s.
    before = match.string[max(0, match.start() - SENTENCE_BACK) : match.start()]
    sentence = re.split(r"[.!?\n]", before)[-1]
    if after:
        sentence += re.split(r"[.!?\n]", match.string[match.end() : match.end() + SENTENCE_BACK])[0]
    return bool(_PAST_WORD.search(sentence)) and not _FUTURE_WORD.search(sentence)


#: A deed said before a written date ("charged on 3 March"): the date is one already gone, not next year's.
_DEED = lazy_compile(
    r"\b(?:charged|debited|billed|paid|refunded|renewed|signed|sent|received|delivered|posted|fitted|serviced|repaired|replaced|"
    r"installed|cancelled|closed|opened|bought|ordered|collected|returned|cleaned|checked|inspected|emailed|phoned|called|rang|"
    r"expired|finished|completed|submitted|handed|went|saw|met|came|left|had|wrote|passed|failed|visited|attended)\b",
    re.IGNORECASE,
)
#: What keeps a day ahead although a deed word is in its sentence: a future word, a rule that repeats, or "to be paid".
_AHEAD = lazy_compile(r"\b(?:every|each|annually|yearly|to be|gets?)\b", re.IGNORECASE)


def _done_already(match: re.Match) -> bool:
    """Whether the sentence up to a written date says the deed on it is done."""
    before = match.string[max(0, match.start() - SENTENCE_BACK) : match.start()]
    sentence = re.split(r"[.!?\n]", before)[-1]
    return bool(_DEED.search(sentence)) and not (_FUTURE_WORD.search(sentence) or _AHEAD.search(sentence))


def _gone_by(match: re.Match, at: date, today: date) -> date:
    """A yearless written date the reader put ahead, taken a year back when the deed on it is done."""
    words = match.group(0).lower()
    if at <= today or re.search(r"\d{4}", words) or not re.search(rf"\b(?:{_MONTH_PATTERN})\b", words) or not _done_already(match):
        return at
    try:
        return at.replace(year=at.year - 1)
    except ValueError:  # 29 February
        return at


def _weekday(match: re.Match, today: date):
    """"Next Friday" is the Friday of next week; "on Friday" is the coming one,
    unless the sentence says it happened: then the latest one, today included.

    Both readings exist in ordinary speech and neither is wrong. The rule is
    written down here so the answer is at least consistent, and the phrase is
    always shown next to the date so a reader can disagree with it.
    """
    which, name = match.group(1).lower(), match.group(2).lower()
    target = WEEKDAY_NUMBERS[name]
    ahead = (target - today.weekday()) % 7
    if which == "last":
        behind = (today.weekday() - target) % 7 or 7
        return (today - timedelta(days=behind), DAY)
    if which == "next":
        return (_monday(today) + timedelta(days=7 + (target - _week_first()) % 7), DAY)
    if which not in ("this", "next") and _happened(match, after=not which):
        return (today - timedelta(days=(today.weekday() - target) % 7), DAY)
    return (today + timedelta(days=ahead), DAY)  # "this"/"on": the coming one


# A clock beside a day phrase. A bare number counts only with "at" before it or
# a colon or am/pm in it, the rule `ai/when._clock` uses, so "on Friday we had 3
# meetings" and "tomorrow, 4 people" keep their day alone.
_MERIDIEM = r"(?:am|pm|a\.m\.|p\.m\.)"
_CLOCK_WORDS = r"(?:noon|midday|midnight)"
_CLOCK_AFTER = lazy_compile(
    rf"^,?\s*(?:(?:at|@|by|around|from)\s*)?(?:{_CLOCK_WORDS}\b|"
    rf"(?P<h>\d{{1,2}})(?::(?P<m>\d{{2}}))?\s*(?P<ap>{_MERIDIEM})?(?![\w:]))",
    re.IGNORECASE,
)
#: "Saturday 9 January at The Crown, 7pm": where it is, then when. Only a clock that says it is one, and none between.
_CLOCK_PAST_PLACE = lazy_compile(
    rf"^,? (?:at|in) [^,.;:!?\n\d]{{2,50}}(?:,\s*(?:at\s+)?|\s+at\s+)"
    rf"(?P<h>\d{{1,2}})(?=:\d|\s*[ap]\.?m)(?::(?P<m>\d{{2}}))?\s*(?P<ap>{_MERIDIEM})?(?![\w:])",
    re.IGNORECASE,
)
_CLOCK_BEFORE = lazy_compile(
    rf"(?:\b(?:at|by|around|from)\s*|@\s*)?(?:\b{_CLOCK_WORDS}|\b"
    rf"(?P<h>\d{{1,2}})(?::(?P<m>\d{{2}}))?\s*(?P<ap>{_MERIDIEM})?)\s+$",
    re.IGNORECASE,
)


def _clock(found: re.Match, evening: bool) -> time | None:
    """The time a `_CLOCK_*` match says, or None if it is not one."""
    said = found.group(0).strip(" ,").lower()
    if found.group("h") is None:
        if "midnight" in said:
            return time(0, 0)
        return time(12, 0)  # noon, midday
    hour, minute = int(found.group("h")), int(found.group("m") or 0)
    meridiem = (found.group("ap") or "").replace(".", "").lower()
    leading = said.split()[0] if said.split() else ""
    if not meridiem and found.group("m") is None and leading not in ("at", "@", "by", "around", "from"):
        return None  # a bare number with nothing saying it is a time
    if hour > 23 or minute > 59 or (meridiem and not 1 <= hour <= 12):
        return None
    return time(hour24(hour, meridiem or ("24" if found.group("h").startswith("0") else None), evening), minute)

def _with_clock(text: str, span: tuple[int, int], mention: Mention) -> tuple[tuple[int, int], Mention]:
    """The mention widened to a clock said right after or right before it."""
    if mention.precision != DAY:
        return span, mention
    evening = bool(re.search(r"evening|night|tonight", mention.phrase, re.IGNORECASE))
    start, end = span
    after = _CLOCK_AFTER.match(text[end:])
    if after and after.group(0).strip(" ,"):
        at = _clock(after, evening)
        if at is not None:
            end += len(after.group(0).rstrip())
            return (start, end), Mention(text[start:end].strip(), mention.at, MINUTE, at)
    before = _CLOCK_BEFORE.search(text[max(0, start - 16):start])
    if before and before.group(0).strip():
        at = _clock(before, evening)
        if at is not None:
            start -= len(before.group(0))
            return (start, end), Mention(text[start:end].strip(), mention.at, MINUTE, at)
    placed = _CLOCK_PAST_PLACE.match(text[end:end + 80])
    if placed and mention.until is None and (at := _clock(placed, evening)):
        return span, Mention(mention.phrase, mention.at, MINUTE, at)
    return span, mention


_SENTENCE_ENDS = lazy_compile(r"\n|[.!?](?:\s|$)")

_DAY_NAMES = "|".join(name for name in WEEKDAY_NUMBERS if name.endswith("day"))
#: Where a note names a day the rules above have no arithmetic for: "by the end of the month", "this weekend", "on the
#: 14th", "a week on Tuesday", "the first Monday of February", "by close of business Friday", "before Christmas". The
#: reminder reader (`ai/recognise.py`) already works each of these out, so it is asked, and only about these places. "At
#: the end of the day" is an idiom, and "on the 3rd floor" is no day: an ordinal counts where the clause ends or goes on.
_CUES = (
    r"\bend of (?:the |this |next )?(?:week|month|year|" + _MONTH_PATTERN + r")\b",
    r"\b(?:by|at|before|until|till|due) (?:the )?(?:(?:month|year)(?:['\u2019]s)?[ -]end|eo[my])\b",
    r"\b(?:this|next|last|the) weekend\b",
    r"\b(?:on|by|before|until|till|due) the \d{1,2}(?:st|nd|rd|th)\b(?=\s*(?:$|[^\w\s]|\n|(?:at|and|or|if|for|with|so|but|to|from|we|i|he|she|they|the|because) ))",
    r"\ba (?:week|fortnight) on (?:" + _DAY_NAMES + r")\b",
    r"\b(?:" + _DAY_NAMES + r") week\b",
    r"\b(?:first|second|third|fourth|last) (?:" + _DAY_NAMES + r") (?:of|in) \w",
    r"\b(?:close of business|end of play|cob|eob|eod) (?:on )?(?:" + _DAY_NAMES + r")\b",
)


#: Some cues turn out to be no day, so more are looked at than are kept.
_MOST_ASKED = 3 * MAX_MENTIONS


@lru_cache(maxsize=1)
def _cue() -> tuple[re.Pattern, re.Pattern]:
    """The cues as one pattern, for lower-cased text and for any. The holidays are the recogniser's own list; the bare
    name is a subject ("Christmas list"), so it counts after "by" and its like, and a named day ("Christmas Eve") anywhere."""
    from tessellate.ai.recognise_holidays import HOLIDAY_NAMES

    held = r"\b(?:by|before|until|till|due|on|at) (?:" + HOLIDAY_NAMES + r")\b"
    pattern = "|".join((*_CUES, held, r"\b(?:christmas|xmas|new year['\u2019]?s?) eve\b"))
    return re.compile(pattern), re.compile(pattern, re.IGNORECASE)


def _asked(text: str, lowered: str | None, now: datetime | date):
    """Each cue's day as the reminder reader has it: (where, what it meant)."""
    scan, either = _cue()
    at_noon = now if isinstance(now, datetime) else datetime.combine(now, time(12))
    cues = scan.finditer(lowered) if lowered is not None else either.finditer(text)
    #: In reading order, and only the first `MAX_MENTIONS` are kept, so a log of deadlines costs no more than a page.
    for cue in islice(cues, _MOST_ASKED):
        from tessellate.ai.recognise import recognise

        start = cue.start() - len(_SENTENCE_ENDS.split(text[max(0, cue.start() - 150) : cue.start()])[-1])
        line = text[start : cue.start()] + _line_of(text, cue.start(), cue.end())[cue.start() - start :]
        for span in recognise(line, now=at_noon):
            where = (start + span.start, start + span.end)
            if span.rank == 0 and where[0] < cue.end() and cue.start() < where[1] and (mention := _of_span(span)):
                yield where, mention
                break


def _of_span(span) -> Mention | None:  # noqa: ANN001
    if span.kind == "date":
        return Mention(span.text, span.value, DAY)
    if span.kind == "datetime":
        return Mention(span.text, span.value.date(), MINUTE, span.value.time())
    if span.kind == "range" and "weekend" in span.text.lower():
        return Mention(span.text, span.value[0], RANGE, until=span.value[1])
    return None


def _line_of(text: str, start: int, end: int) -> str:
    """The sentence a phrase is in, a line at most: what its bare hour is read by."""
    before = _SENTENCE_ENDS.split(text[max(0, start - 150):start])[-1]
    return before + text[start:end] + _SENTENCE_ENDS.split(text[end:end + 150])[0]


def _resolved(resolve, match, today: date) -> Mention | None:  # noqa: ANN001
    """What a matched phrase means, or None for one we thought we understood and didn't."""
    try:
        answer = resolve(match, today)
    except (ValueError, KeyError, TypeError):
        return None
    if answer is None:
        return None
    at, precision, *last = answer
    if precision == DAY and not last:
        at = _gone_by(match, at, today)
    return Mention(match.group(0), at, precision, until=last[0] if last else None)


#: A web address: the day in its path is the address's own.
_ADDRESS = lazy_compile(r"https?://[^\s<>()\[\]\"]+")


def find(text: str, now: datetime | date) -> list[Mention]:
    """Every temporal phrase in `text`, resolved against `now`.

    Overlapping matches are resolved in favour of the earliest, longest one,
    so "the day after tomorrow" is never also counted as "tomorrow".
    """
    today = now.date() if isinstance(now, datetime) else now
    text = without_link_names(text or "")  # a day in a link or an address is not one this note says
    if "://" in text:
        text = _ADDRESS.sub(lambda m: "x" * len(m[0]), text)
    claimed = bytearray(len(text))  # one mark a character: a list of spans was walked for every phrase, quadratic on a long log
    found: list[tuple[int, Mention]] = []
    lowered = text.lower()
    if len(lowered) != len(text):  # "İ" lowers to two characters: the places would not match
        lowered = None

    def take(span: tuple[int, int], mention: Mention) -> None:
        with heard_in(_line_of(text, *span)):
            span, mention = _with_clock(text, span, mention)
        claimed[slice(*span)] = b"\1" * (span[1] - span[0])
        found.append((span[0], mention))

    #: First: "by the end of next month" holds "next month", and "a week on Tuesday" holds "on Tuesday".
    for span, mention in islice(_asked(text, lowered, now), MAX_MENTIONS):
        if claimed.find(1, *span) < 0:
            take(span, mention)
    for pattern, resolve in _COMPILED:
        for match in _matches(pattern, text, lowered):
            span = match.span()
            if claimed.find(1, *span) >= 0:
                continue
            if (mention := _resolved(resolve, match, today)) is not None:
                take(span, mention)
    found.sort(key=lambda pair: pair[0])
    return _said_once([mention for _, mention in found])[:MAX_MENTIONS]


def _said_once(found: list[Mention]) -> list[Mention]:
    """A month or a year that a named day already falls in is that day said twice ("in six months. Next check-up
    is 9 June"), so only the day is kept."""
    days = [m.at for m in found if m.precision in (DAY, MINUTE)]
    months, years = {(d.year, d.month) for d in days}, {d.year for d in days}
    return [
        m for m in found
        if not (m.precision == MONTH and (m.at.year, m.at.month) in months) and not (m.precision == YEAR and m.at.year in years)
    ]
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


_MINUTES = re.compile(r"(\d{1,4}) ?(?:m|min|mins)")


def minutes(text: str) -> int | None:
    """"10 min", "10m": nothing but the minutes."""
    found = _MINUTES.fullmatch(text)
    return int(found[1]) if found else None


def closing_minutes(text: str) -> dict | None:
    """"Cabinet 10 min" and "Cabinet 10m" as typed: the words and the minutes."""
    head, _, tail = text.rpartition(" ")
    minutes = re.fullmatch(r"(\d{1,3})(?:m|min|mins|minutes)", tail)
    if not minutes and tail in ("m", "min", "mins", "minutes"):
        head, _, number = head.rpartition(" ")
        minutes = re.fullmatch(r"(\d{1,3})", number)
    return {"text": head.rstrip(), "minutes": int(minutes[1])} if minutes and head else None
