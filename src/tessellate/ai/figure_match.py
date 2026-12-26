"""The same figure said another way: "30k" is the "£30,000" a note holds, "half past seven" its 19:30.

An answer's figures were looked for as they are written, so a true one in another form read as made up and was cut
(review of 2026-12-26: "Your salary is 30k." over a note of the pay). Here a figure is read for what it says (a day, a
clock time, a length of time, an amount) and held against what the notes say, what follows from it (a total, a yearly
sum, an age, the days until) and what may be counted in it (the names a note lists).

It errs towards finding a figure held: the caller takes an answer's words away on "not held", and a true answer cut is
worse than a doubtful one left."""

from __future__ import annotations

import calendar
import re
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import NamedTuple

from tessellate.ai import recognise, utilities
from tessellate.core.calendar_words import WEEKDAY_ALT_LOWER
from tessellate.core.lazyre import lazy_compile

DAY, TIME, SPAN, NUMBER = "day", "time", "span", "number"


class Read(NamedTuple):
    """One thing read this turn: its words, and the day they were written, which their "today" means."""

    text: str
    written: date | None = None


class Figure(NamedTuple):
    """`value` is (first, last) for a day, minutes for a time, seconds for a span, and every reading of a number."""

    kind: str
    value: object
    said: str
    start: int
    end: int
    near: bool = False  # said as a round one: "about 30k"


_SCALES = {"k": 1e3, "thousand": 1e3, "grand": 1e3, "m": 1e6, "mil": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9, "hundred": 100, "dozen": 12}
_DIGITS = lazy_compile(
    r"(?:(?<![\w.])|(?<=\d[a-zA-Z]))[£$€]?(?P<n>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?P<half> and a half)?(?: ?(?P<scale>k|thousand|grand|mil|m|million|bn|billion|hundred|dozen)\b)?",
    re.IGNORECASE,
)
_WORDED = lazy_compile(
    r"\b(?:(?P<half>half) (?:a |an )?|(?P<one>an?|a couple of) )(?P<scale>hundred|thousand|grand|million|billion|dozen)\b|\b(?P<pair>a couple|a pair|both|twice)\b", re.IGNORECASE
)
_NEAR = lazy_compile(
    r"(?:\b(?:about|around|roughly|nearly|almost|approximately|approx\.?|some|circa|close to|just (?:over|under)|over|under|(?:more|less) than|up to|at least)|~|≈) ?(?:[£$€] ?)?$",
    re.IGNORECASE,
)
_SO = lazy_compile(r"^ ?(?:or so|ish|-ish|\+)", re.IGNORECASE)
_WEEKDAY_ONLY = lazy_compile(rf"^(?:(?:on|this|next|last|every) )*(?:{WEEKDAY_ALT_LOWER})s?$", re.IGNORECASE)
_WITH_YEAR = lazy_compile(r"\b(?:19|20)\d\d\b")
#: Which year is meant is said without its number.
_YEAR_MEANT = lazy_compile(r"\b(?:19|20)\d\d\b|\b(?:this|last|next) year\b|\b(?:today|tomorrow|yesterday|tonight)\b", re.IGNORECASE)
#: The day a word gives by counting from today: "in three weeks" may mean any day of that week.
_COUNTED = lazy_compile(r"\b(day|week|fortnight|month|year)s?\b", re.IGNORECASE)
_SLACK = {"day": 0, "week": 3, "fortnight": 4, "month": 15, "year": 183}
#: "£30,000 a year", "twice a day": how often, not a length of time.
_RATE = lazy_compile(r"^(?:an?|per|each|every) (?P<unit>day|week|fortnight|month|year)$", re.IGNORECASE)
_PER_YEAR = {"day": 365.0, "week": 52.0, "fortnight": 26.0, "month": 12.0, "year": 1.0}
_A_RATE = lazy_compile(r"\b(?:an?|per|each|every) (day|week|fortnight|month|year)\b|\b(dai|week|month|year|annual)ly\b", re.IGNORECASE)
_OF_THE_DAY = lazy_compile(r" ?(?:o'?clock|in the (?:morning|(?P<late>afternoon|evening))|at night)\b", re.IGNORECASE)
_LISTED = lazy_compile(r"\s*(?:,|&|\+|;|\band\b)\s*", re.IGNORECASE)
_BULLET = lazy_compile(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+\S")
_CLAUSE = lazy_compile(r"[:.!?\n()]+")
#: A year on its own, not a sum of money or a longer figure.
_A_YEAR = lazy_compile(r"(?<![£$€\w.,:/-])(?:19|20)\d\d(?![\w%]|[.,:/-]\d)")
_DAY_SECONDS = 86400.0
#: The most a reader takes of one thing: a long page is read by its start, as the prompt sends it.
_MOST = 20_000


def _near(text: str, start: int, end: int) -> bool:
    return bool(_NEAR.search(text[max(0, start - 16) : start]) or _SO.match(text[end : end + 6]))


def _numbers(text: str) -> list[Figure]:
    found = []

    def add(value: float, m: re.Match, others: tuple = ()) -> None:
        found.append(Figure(NUMBER, frozenset((value, *others)), m.group(0).strip(), m.start(), m.end(), _near(text, m.start(), m.end())))

    for m in _DIGITS.finditer(text):
        value = float(m["n"].replace(",", "")) + (0.5 if m["half"] else 0)
        scale = _SCALES.get((m["scale"] or "").lower())
        add(value * scale if scale else value, m, (value,) if m["scale"] in ("k", "m") else ())
    taken = [(f.start, f.end) for f in found]
    for m in _WORDED.finditer(text):
        add(2 if m["pair"] else _SCALES[m["scale"].lower()] * (0.5 if m["half"] else 2 if (m["one"] or "").lower().startswith("a c") else 1), m)
    for start, end, value in utilities.word_numbers(text):
        if not any(a < end and start < b for a, b in taken):
            found.append(Figure(NUMBER, frozenset((float(value),)), text[start:end], start, end, _near(text, start, end)))
    return found


def _of_span(span: recognise.Span, said: str, near: bool) -> list[Figure]:
    """What one thing the recogniser read says, as figures; nothing for a number, which `_numbers` reads."""
    value, at = span.value, (said, span.start, span.end, near)
    if isinstance(value, datetime):
        return [Figure(DAY, (value.date(), value.date()), *at), Figure(TIME, value.hour * 60 + value.minute, *at)]
    if isinstance(value, date):
        return [Figure(DAY, (value, value), *at)]
    if isinstance(value, time):
        return [Figure(TIME, value.hour * 60 + value.minute, *at)]
    if isinstance(value, timedelta):
        return [] if _RATE.match(said) else [Figure(SPAN, value.total_seconds(), *at)]
    if isinstance(value, tuple) and len(value) >= 2:
        first, last = value[0], value[1]
        if isinstance(first, datetime) and isinstance(last, datetime):
            return [Figure(DAY, (first.date(), last.date()), *at), *(Figure(TIME, end.hour * 60 + end.minute, *at) for end in (first, last))]
        if isinstance(first, date) and isinstance(last, date):
            return [Figure(DAY, (first, last), *at)]
        if isinstance(first, time) and isinstance(last, time):
            return [Figure(TIME, end.hour * 60 + end.minute, *at) for end in (first, last)]
    return []


def figures(text: str, now: datetime) -> list[Figure]:
    """Each figure in `text`, in order: its days, times and lengths of time, and the numbers that are part of none."""
    text = text[:_MOST]
    timed = [f for s in recognise.recognise(text, now=now) for f in _of_span(s, text[s.start : s.end], _near(text, s.start, s.end))]
    covered = [(f.start, f.end) for f in timed]
    for m in _A_YEAR.finditer(text):
        if not any(a < m.end() and m.start() < b for a, b in covered):
            timed.append(Figure(DAY, (date(int(m[0]), 1, 1), date(int(m[0]), 12, 31)), m[0], m.start(), m.end()))
            covered.append((m.start(), m.end()))
    numbers = [_as_hour(n, text) for n in _numbers(text) if not any(a < n.end and n.start < b for a, b in covered)]
    return sorted([*timed, *numbers], key=lambda f: f.start)


def _as_hour(number: Figure, text: str) -> Figure:
    """"Three in the afternoon" is a time, in words the recogniser does not read; any other number is left one."""
    said, hour = _OF_THE_DAY.match(text, number.end), min(number.value)
    if not said or hour not in range(1, 13):
        return number
    late = said["late"] and hour != 12
    return number._replace(kind=TIME, value=(int(hour) + (12 if late else 0)) * 60, said=text[number.start : said.end()], end=said.end())


def _listed(text: str) -> set[int]:
    """How many things the text lists: its bullets, its names ("Mia and Leo"), or its short items ("eggs, milk, bread")."""
    counts = {len(_BULLET.findall(text))}
    for clause in _CLAUSE.split(text):
        items = [item.strip() for item in _LISTED.split(clause) if item.strip()]
        names = [i for i in items if re.match(r"[A-Z][\w'-]*(?: [A-Z][\w'-]*)?\b", i)]
        if len(items) >= 2 and len(names) == len(items) or len(items) >= 3 and all(len(i.split()) <= 4 for i in items[1:-1]):
            counts.add(len(items))
        run = re.search(r"\b[A-Z][\w'-]+(?:(?:, | and | & |, and )[A-Z][\w'-]+)+", clause)
        if run:
            counts.add(len([i for i in _LISTED.split(run.group(0)) if i.strip()]))
    return counts - {0, 1}


def _same(said: float, held: float, near: bool) -> bool:
    if said == held:
        return True
    if near:
        return abs(said - held) <= 0.1 * abs(held)
    return held != int(held) and abs(said - held) <= 0.5 and said == int(said) and abs(held) >= 2


class Held:
    """What the things read hold, as figures and as what follows from them."""

    def __init__(self, reads: Iterable[Read | str], now: datetime):
        self.now = now
        self.days: list[tuple[date, date, bool]] = []  # first, last, its year was said
        self.times: set[int] = set()
        self.spans: set[float] = set()
        self.numbers: set[float] = set()
        self.hours: set[float] = set()  # every number, one that is part of a day or a time too
        self.measures: set[tuple[str, float]] = set()
        self.month_days: set[int] = set()
        self.years: set[int] = set()
        self.squeezed = ""
        totals: list[float] = []
        for read in reads:
            read = Read(read) if isinstance(read, str) else read
            totals += self._take(read)
        self.numbers |= {round(sum(totals), 2)} if len(totals) > 1 else set()

    def _take(self, read: Read) -> list[float]:
        """One read thing's figures, and the sums of money in it."""
        text = read.text[:_MOST]
        now = datetime.combine(read.written, time(12)) if read.written else self.now
        days: list[tuple[date, date, bool]] = []
        spans: list[float] = []
        lengths: list[tuple[float, str]] = []
        times: list[int] = []
        for f in figures(text, now):
            if f.kind == NUMBER:
                self.numbers |= f.value
            elif f.kind == DAY:
                days.append((*f.value, bool(_WITH_YEAR.search(f.said)) or read.written is not None or bool(_COUNTED.search(f.said))))
            elif f.kind == TIME:
                times.append(f.value)
            elif f.kind == SPAN:
                spans.append(f.value)
                lengths.append((f.value, f.said))
        for s in recognise.recognise(text, now=now):
            if s.kind == "ordinal":
                self.month_days.add(int(s.value))
        self.hours |= {v for f in _numbers(text) for v in f.value}
        self.years |= {int(y) for y in _WITH_YEAR.findall(text)}
        self.squeezed += re.sub(r"[\s\-().,]", "", text) + " "
        self.days += [*days, *((_later(a, *s), _later(b, *s), True) for a, b, _ in days[:6] for s in lengths[:4] if s[0] >= _DAY_SECONDS)]
        self.times |= set(times)
        self.spans |= set(spans)
        self.spans |= {abs(b - a) * 60.0 for i, a in enumerate(times[:6]) for b in times[i + 1 : 6]}
        single = [a for a, b, _ in days[:6] if a == b]
        self.spans |= {abs((b - a).days) * _DAY_SECONDS for i, a in enumerate(single) for b in single[i + 1 :]}
        self.spans |= {(b - a).days * _DAY_SECONDS for a, b, _ in days if b > a}
        self.numbers |= {float(n) for n in _listed(text)}
        measured = recognise.measures(text)
        self.measures |= {(m[0], m[1]) for m in measured}
        return self._worked(text, [m[1] for m in measured if m[0] == "money"])

    def _worked(self, text: str, money: list[float]) -> list[float]:
        """The sums that follow from a note's money: its total, and a rate over another length of time."""
        sums = money or [value for f in _numbers(text) if f.said[:1] in "£$€" for value in f.value]
        if len(sums) > 1:
            self.numbers.add(round(sum(sums), 2))
        if rate := _A_RATE.search(text):
            each = _PER_YEAR.get((rate[1] or {"dai": "day", "annual": "year"}.get((rate[2] or "").lower(), rate[2] or "")).lower(), 1.0)
            for value in [*sums, *(v for f in _numbers(text) for v in f.value)]:
                self.numbers |= {round(value * each / over, 2) for over in _PER_YEAR.values()}
        return sums

    def backs(self, figure: Figure) -> bool:
        """Whether a figure of an answer is one of these, or follows from them."""
        if figure.kind == DAY:
            return self._backs_day(figure)
        if figure.kind == TIME:
            return self._backs_time(figure)
        if figure.kind == SPAN:
            return self._backs_span(figure)
        digits = re.sub(r"\D", "", figure.said)
        if len(digits) >= 6 and digits in self.squeezed:
            return True
        return any(_same(v, held, figure.near) for v in figure.value for held in self.numbers) or self._is_an_age(figure)

    def _backs_day(self, figure: Figure) -> bool:
        first, last = figure.value
        if _WEEKDAY_ONLY.match(figure.said):
            return any(a == b and a.weekday() == first.weekday() for a, b, _ in self.days)
        counted = None if _YEAR_MEANT.search(figure.said) else _COUNTED.search(figure.said)
        slack = timedelta(days=_SLACK[counted[1].lower()] if counted else 0)
        loose = not _YEAR_MEANT.search(figure.said)
        if first == last and first.day in self.month_days or figure.said.isdigit() and first.year in self.years:
            return True
        for a, b, exact in self.days:
            if first - slack <= a and b <= last + slack:
                return True
            if (loose or not exact) and abs(a.year - first.year) <= 1 and _in_year(a, first) >= first and _in_year(b, last) <= last:
                return True
        return False

    def _backs_time(self, figure: Figure) -> bool:
        said, bare = figure.value, not re.search(r"[ap]\.?m|\d\d:\d\d|noon|midnight|morning|evening|afternoon|night", figure.said, re.IGNORECASE)
        near = 15 if figure.near else 0
        if any(abs(said - held) <= near or bare and abs(said % 720 - held % 720) <= near for held in self.times):
            return True
        #: "School run at 8": the note's own hour has no half of the day, so "8am" and "8pm" both say it.
        return said % 60 == 0 and float(said // 60 % 12 or 12) in self.hours

    def _backs_span(self, figure: Figure) -> bool:
        said, unit = figure.value, _unit_seconds(figure.said)
        if any(abs(said - held) <= (0.1 * held if figure.near else 0.02 * held) for held in self.spans):
            return True
        #: "In 5 weeks", "3 months ago", "42 years old": the time between now and a day that was read.
        away = {abs((d - self.now.date()).days) * _DAY_SECONDS for a, b, _ in self.days for d in (a, b)}
        if unit >= _DAY_SECONDS and any(abs(said - gap) <= max(unit / 2, _DAY_SECONDS if unit > _DAY_SECONDS else 0) for gap in away):
            return True
        return unit > 300 * _DAY_SECONDS and self._years(round(said / unit)) or any(n * unit == said for n in self.numbers if n > 1)

    def _is_an_age(self, figure: Figure) -> bool:
        return any(v == int(v) and 1 < v < 130 and self._years(int(v)) for v in figure.value)

    def _years(self, count: int) -> bool:
        today = self.now.date()
        dated = {today.year - a.year - ((today.month, today.day) < (a.month, a.day)) for a, b, exact in self.days if a == b and exact and a < today}
        return count in dated or any(count in (today.year - y, today.year - y - 1) for y in self.years if y < today.year - 1)


def _later(day: date, seconds: float, said: str) -> date:
    """`day` and a length of time: "two years from May 2026" keeps the day of the month, which adding days does not."""
    unit = _unit_seconds(said)
    months = round(seconds / unit) * (12 if unit > 300 * _DAY_SECONDS else 1) if unit > 28 * _DAY_SECONDS else 0
    if not months:
        return day + timedelta(seconds=seconds)
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    if not 1 <= year <= 9999:
        return day
    last = calendar.monthrange(year, month + 1)[1]
    ends = day.day == calendar.monthrange(day.year, day.month)[1]
    return date(year, month + 1, last if ends else min(day.day, last))


def _in_year(day: date, other: date) -> date:
    try:
        return day.replace(year=other.year)
    except ValueError:  # 29 February
        return day.replace(year=other.year, day=28)


def _unit_seconds(said: str) -> float:
    low = said.lower()
    for word, days in (("year", 365.25), ("month", 30.4375), ("fortnight", 14), ("week", 7), ("day", 1)):
        if word in low:
            return days * _DAY_SECONDS
    return 3600.0 if "h" in low else 60.0
