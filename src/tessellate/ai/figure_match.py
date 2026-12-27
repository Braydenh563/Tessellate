"""The same figure said another way: "30k" is the "£30,000" a note holds, "half past seven" its 19:30.

An answer's figures were looked for as they are written, so a true one in another form read as made up and was cut
(review of 2026-12-26: "Your salary is 30k." over a note of the pay). Here a figure is read for what it says (a day, a
clock time, a length of time, an amount) and held against what the notes say, what follows from it (a total, a yearly
sum, an age, the days until) and what may be counted in it (the names a note lists).

It errs towards finding a figure held: the caller takes an answer's words away on "not held", and a true answer cut is
worse than a doubtful one left."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from itertools import combinations
from typing import NamedTuple

from tessellate.ai import recognise, utilities
from tessellate.ai.recognise_around import same_day_months_on
from tessellate.core.calendar_words import MONTH_ALT, WEEKDAY_ALT_LOWER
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
#: The day a word gives by counting from today: "in three weeks" may mean any day of that week.
_COUNTED = lazy_compile(r"\b(day|week|fortnight|month|year)s?\b", re.IGNORECASE)
_SLACK = {"day": 0, "week": 3, "fortnight": 4, "month": 15, "year": 183}
#: "£30,000 a year", "twice a day": how often, not a length of time.
_RATE = lazy_compile(r"^(?:an?|per|each|every) (?P<unit>day|week|fortnight|month|year)$", re.IGNORECASE)
_PER_YEAR = {"day": 365.0, "week": 52.0, "fortnight": 26.0, "month": 12.0, "year": 1.0}
_A_RATE = lazy_compile(r"\b(?:an?|per|each|every) (day|week|fortnight|month|year)\b|\b(dai|week|month|year|annual)ly\b", re.IGNORECASE)
#: By its capital, and "May" only after a word that a month follows: "May I", "Will May come".
_A_MONTH = lazy_compile(rf"\b(?!May\b)(?:{MONTH_ALT})\b|(?<=\bfor )May\b|(?<=\bis )May\b|(?<=\bof )May\b|(?<=\buntil )May\b|(?<=\bdue )May\b")
_WAS_DONE = lazy_compile(r"\b(?:was|were|had|did|went|last|\w{3,}ed)\b", re.IGNORECASE)
_GOES_ON = lazy_compile(
    r"\b(?:next|due|until|till|again|will|every|each|yearly|annual(?:ly)?|monthly|weekly|daily|booked|scheduled|planned|moved|expires?|renew\w*|runs? out|ends?|is|are|in \d+|(?:every|once|twice) an?|an? year)\b",
    re.IGNORECASE,
)
_NEXT = lazy_compile(r"\b(?:next|upcoming|coming up|due (?:again|for))\b", re.IGNORECASE)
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
    found = [_figure_of(text, m.start(), m.end(), _in_digits(m)) for m in _DIGITS.finditer(text)]
    taken = [(f.start, f.end) for f in found]
    found += [_figure_of(text, m.start(), m.end(), (_in_words(m),)) for m in _WORDED.finditer(text)]
    free = [w for w in utilities.word_numbers(text) if not any(a < w[1] and w[0] < b for a, b in taken)]
    return found + [_figure_of(text, start, end, (float(value),)) for start, end, value in free]


def _figure_of(text: str, start: int, end: int, values: tuple[float, ...]) -> Figure:
    return Figure(NUMBER, frozenset(values), text[start:end].strip(), start, end, _near(text, start, end))


def _in_digits(m: re.Match) -> tuple[float, ...]:
    """"30k" is 30,000; "5 m" is five metres as well as five million."""
    value = float(m["n"].replace(",", "")) + (0.5 if m["half"] else 0)
    scale = _SCALES.get((m["scale"] or "").lower())
    if not scale:
        return (value,)
    return (value * scale, value) if m["scale"] in ("k", "m") else (value * scale,)


def _in_words(m: re.Match) -> float:
    """"Half a million", "a couple of hundred", "a pair"."""
    if m["pair"]:
        return 2.0
    many = 0.5 if m["half"] else 2 if (m["one"] or "").lower().startswith("a c") else 1
    return _SCALES[m["scale"].lower()] * many


def _of_span(span: recognise.Span, said: str, near: bool) -> list[Figure]:
    """What one thing the recogniser read says, as figures; nothing for a number, which `_numbers` reads."""
    value, at = span.value, (said, span.start, span.end, near)
    if isinstance(value, timedelta):
        return [] if _RATE.match(said) else [Figure(SPAN, value.total_seconds(), *at)]
    ends = value[:2] if isinstance(value, tuple) and len(value) >= 2 else (value, value)
    if not all(isinstance(end, (date, time)) for end in ends) or isinstance(ends[0], time) != isinstance(ends[1], time):
        return []
    days = tuple(end.date() if isinstance(end, datetime) else end for end in ends if isinstance(end, date))
    clocks = dict.fromkeys(end.hour * 60 + end.minute for end in ends if isinstance(end, (datetime, time)))
    return [*([Figure(DAY, days, *at)] if days else []), *(Figure(TIME, clock, *at) for clock in clocks)]


def figures(text: str, now: datetime) -> list[Figure]:
    """Each figure in `text`, in order: its days, times and lengths of time, and the numbers that are part of none."""
    text = text[:_MOST]
    timed = [f for s in recognise.recognise(text, now=now) for f in _of_span(s, text[s.start : s.end], _near(text, s.start, s.end))]
    timed += [Figure(DAY, (date(int(m[0]), 1, 1), date(int(m[0]), 12, 31)), m[0], m.start(), m.end()) for m in _outside(_A_YEAR, text, timed)]
    timed += [f._replace(start=m.start(), end=m.end()) for m in _outside(_A_MONTH, text, timed) for f in _month(m[0], now)]
    numbers = [_as_hour(n, text) for n in _numbers(text) if not any(f.start < n.end and n.start < f.end for f in timed)]
    return sorted([*timed, *numbers], key=lambda f: f.start)


def _outside(pattern: re.Pattern, text: str, taken: list[Figure]) -> list[re.Match]:
    """The matches that are part of no figure already read."""
    return [m for m in pattern.finditer(text) if not any(f.start < m.end() and m.start() < f.end for f in taken)]


def _month(name: str, now: datetime) -> list[Figure]:
    """A month with no "in" before it ("scheduled for March", "it is September"), read as the one with it is."""
    return [f for s in recognise.recognise(f"in {name}", now=now) for f in _of_span(s, name, False) if f.kind == DAY]


def _as_hour(number: Figure, text: str) -> Figure:
    """"Three in the afternoon" is a time, in words the recogniser does not read; any other number is left one."""
    said, hour = _OF_THE_DAY.match(text, number.end), min(number.value)
    if not said or hour not in range(1, 13):
        return number
    late = said["late"] and hour != 12
    return number._replace(kind=TIME, value=(int(hour) + (12 if late else 0)) * 60, said=text[number.start : said.end()], end=said.end())


def asks_next(question: str) -> bool:
    return bool(_NEXT.search(question))


def is_over(text: str) -> bool:
    return bool(_WAS_DONE.search(text) and not _GOES_ON.search(text))


def _values(numbers: Iterable[Figure]) -> set[float]:
    return {v for f in numbers for v in f.value}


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

    def __init__(self, reads: Iterable[Read | str], now: datetime, to_come: bool = False):
        self.now = now
        #: Asked when the next one is: "serviced in March" says when the last one was, and no day to come.
        self.to_come = to_come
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
        found = figures(text, now)
        days = [(*f.value, read.written is not None or _fixes_the_year(f.said)) for f in found if f.kind == DAY]
        self.numbers |= _values(f for f in found if f.kind == NUMBER) | set(map(float, _listed(text)))
        self.month_days |= {int(s.value) for s in recognise.recognise(text, now=now) if s.kind == "ordinal"}
        self.hours |= _values(_numbers(text))
        self.years |= set(map(int, _WITH_YEAR.findall(text)))
        self.squeezed += re.sub(r"[\s\-().,]", "", text) + " "
        self._take_times([] if self.to_come and is_over(text) else days, found)
        measured = recognise.measures(text)
        self.measures |= {(m[0], m[1]) for m in measured}
        return self._worked(text, [m[1] for m in measured if m[0] == "money"])

    def _take_times(self, days: list[tuple[date, date, bool]], found: list[Figure]) -> None:
        """The days, times and lengths of time of one thing, and what follows: the end of a lease, the hours between two."""
        lengths, times = [f for f in found if f.kind == SPAN], [f.value for f in found if f.kind == TIME]
        ends = [(_later(a, f), _later(b, f), True) for a, b, _ in days[:6] for f in lengths[:4] if f.value >= _DAY_SECONDS]
        self.days += [*days, *ends]
        self.times |= set(times)
        single = [a for a, b, _ in days[:6] if a == b]
        self.spans |= {f.value for f in lengths} | {(b - a).days * _DAY_SECONDS for a, b, _ in days if b > a}
        self.spans |= {abs(b - a) * 60.0 for a, b in combinations(times[:6], 2)}
        self.spans |= {abs((b - a).days) * _DAY_SECONDS for a, b in combinations(single, 2)}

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
        if first == last and first.day in self.month_days or figure.said.isdigit() and first.year in self.years:
            return True
        open_year = not recognise.says_which_year(figure.said)
        slack = _slack(figure.said) if open_year else timedelta(0)
        if any(first - slack <= a and b <= last + slack for a, b, _ in self.days):
            return True
        return any(_same_in_its_year(a, b, first, last) for a, b, exact in self.days if open_year or not exact)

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


def _later(day: date, length: Figure) -> date:
    """`day` and a length of time: "two years from May 2026" keeps the day of the month, which adding days does not."""
    unit = _unit_seconds(length.said)
    try:
        if unit <= 28 * _DAY_SECONDS:
            return day + timedelta(seconds=length.value)
        months = round(length.value / unit) * (12 if unit > 300 * _DAY_SECONDS else 1)
        #: The last day of a month moves to the last of the other: the day after it, moved, less one.
        after = day + timedelta(days=1)
        return same_day_months_on(after, months) - timedelta(days=1) if after.day == 1 else same_day_months_on(day, months)
    except (OverflowError, ValueError):
        return day


def _same_in_its_year(a: date, b: date, first: date, last: date) -> bool:
    """Whether a day held is the one said, the year of one of them left open."""
    return abs(a.year - first.year) <= 1 and _in_year(a, first) >= first and _in_year(b, last) <= last


def _in_year(day: date, other: date) -> date:
    try:
        return day.replace(year=other.year)
    except ValueError:  # 29 February
        return day.replace(year=other.year, day=28)


def _slack(said: str) -> timedelta:
    counted = _COUNTED.search(said)
    return timedelta(days=_SLACK[counted[1].lower()] if counted else 0)


def _fixes_the_year(said: str) -> bool:
    return bool(_WITH_YEAR.search(said) or _COUNTED.search(said))


def _unit_seconds(said: str) -> float:
    low = said.lower()
    for word, days in (("year", 365.25), ("month", 30.4375), ("fortnight", 14), ("week", 7), ("day", 1)):
        if word in low:
            return days * _DAY_SECONDS
    return 3600.0 if "h" in low else 60.0
