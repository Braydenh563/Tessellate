"""One stretch of days being counted for the Statistics page and the dashboard's widgets: the figures, charts and lists
its sections are made of (`stats_page.py`), each carrying the address of what it counted (`opens`).

`only` keeps a sheet to the keys asked for, so the dashboard's few figures (`stats_widgets.py`) are made by these same
functions without the cost of the rest of the page."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta

from tessellate.ai import stats_group, stats_period
from tessellate.ai.stats_book import THINGS, Item, Narrow
from tessellate.ai.stats_period import ALL, Period
from tessellate.ai.stats_phrase import Desk, opens, rows, sentence, size
from tessellate.ai.stats_say import titles

#: A calendar map of days is a year at most: 53 whole weeks.
HEAT_DAYS = 371
#: Bars of a ranking, and the rows of a list, before "show all" opens the rest.
TOP = 8


@dataclass
class Sheet:
    """One page being counted: the desk, its period and the one before it, if the notebook reaches back that far."""

    desk: Desk
    period: Period
    back: Period | None = None
    only: frozenset[str] | None = None
    top: int = TOP
    #: Marks with something in them, or names, before a chart has a shape to see: a widget draws even one.
    few: int = 2
    _whole: Period = field(init=False)
    _bars: dict[tuple, list[stats_group.Bar]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self._whole = stats_period.named(ALL, self.desk.today)

    def wants(self, key: str) -> bool:
        return self.only is None or key in self.only

    @property
    def days(self) -> int:
        """The days it covers: from the notebook's first where the period has no first of its own."""
        first = self.period.first or began(self.desk) or self.period.last
        return (self.period.last - first).days + 1

    def notes(self) -> list[Item]:
        return self.desk.items("notes", self.period)

    def n(self, key: str, narrow: Narrow = Narrow(), period: Period | None = None) -> int:
        return self.desk.count(key, period or self.period, narrow)

    def figure(self, key: str, label: str, narrow: Narrow = Narrow()) -> dict | None:
        if not self.wants(key):
            return None
        return figure(self.desk, key, label, self.n(key, narrow), self.period, narrow, self.desk.count(key, self.back, narrow) if self.back else None)

    def standing(self, key: str, label: str, period: Period | None = None, name: str = "") -> dict | None:
        """How things stand now, whatever days the page is on: nothing to set it against."""
        if not self.wants(name or key):
            return None
        whole = period or self._whole
        return {**figure(self.desk, key, label, self.desk.count(key, whole), whole, Narrow(), None), "key": name or key, "standing": True}

    def bars(self, key: str, by: str, narrow: Narrow = Narrow(), period: Period | None = None) -> list[stats_group.Bar]:
        asked = (key, by, narrow, period or self.period)
        if asked not in self._bars:  # a part's words and its chart are of the same bars
            self._bars[asked] = stats_group.grouped(self.desk.book, self.desk.session, key, period or self.period, narrow, by, self.desk.first_day)
        return self._bars[asked]


def began(desk: Desk) -> date | None:
    return min((item.at.date() for item in desk.book.all("notes") if item.at), default=None)


def figure(desk: Desk, key: str, label: str, n: int, period: Period, narrow: Narrow, before: int | None) -> dict:
    thing = THINGS[key]
    one, _, many = label.partition("|")
    made = {"key": key, "label": one if n == 1 or not many else many, "value": n, "before": before, "opens": opens(key, period, narrow), "said": f"{sentence(desk, key, period, narrow, n)}."}
    if thing.measure == "bytes":  # a number of bytes is read as its size
        made |= {"shown": size(n), "shown_before": size(before) if before else ""}
    return made


def plain(key: str, label: str, n: int, said: str, before: int | None = None, shown: str = "") -> dict:
    """A figure worked out from others (an average, a share): there is no list of things that is it, so nothing opens."""
    one, _, many = label.partition("|")
    return {"key": key, "label": one if n == 1 or not many else many, "value": n, "before": before, "said": said} | ({"shown": shown} if shown else {})


def share(part: int, whole: int) -> int:
    """`part` of `whole` in whole percent, never 0 or 100 while that is not true of it."""
    if not whole:
        return 0
    rounded = round(100 * part / whole)
    return min(max(rounded, 1 if part else 0), 100 if part == whole else 99)


# --- figures that are one day or one run of days -------------------------------------


def best_day(sheet: Sheet, key: str, name: str, label: str) -> dict | None:
    """The day with the most of a thing, the latest where two tie, with its date beside it. None for a single day."""
    if not sheet.wants(name) or sheet.days < 2:
        return None
    held: dict[date, int] = {}
    for item in sheet.notes():
        if item.at:
            held[item.at.date()] = held.get(item.at.date(), 0) + (item.weight if key == "words" else 1)
    day = max(held, key=lambda one: (held[one], one), default=None)
    if day is None or held[day] < sheet.few:
        return None
    unit = THINGS[key].noun(held[day])
    said = f"{unit} on {stats_period.span_words(Period(day, day, 'day'), sheet.desk.today)}, {label}"
    return {**figure(sheet.desk, key, said, held[day], Period(day, day, "day"), Narrow(), None), "key": name, "day": day.isoformat()}


def words_a_day(sheet: Sheet) -> dict | None:
    """The words written over the days there were, the ones with nothing written too."""
    if not sheet.wants("words_day") or sheet.days < 2:
        return None
    back = sheet.back
    before = round(sheet.n("words", period=back) / back.days) if back and back.days else None
    n, when = round(sheet.n("words") / sheet.days), stats_period.words(sheet.period, sheet.desk.today, sheet.desk.first_day)
    return plain("words_day", "word a day|words a day", n, f"You wrote about {n:,} {THINGS['words'].noun(n)} a day{f' {when}' if when else ''}.", before)


# --- the charts --------------------------------------------------------------------


def chart(sheet: Sheet, key: str, by: str, title: str, narrow: Narrow = Narrow(), least: int = 3) -> dict | None:
    """One count over time or the clock, where there is a shape to see: three marks or more and two of them not empty."""
    if not sheet.wants(f"{key}-{by}"):
        return None
    bars = sheet.bars(key, by, narrow)
    if len(bars) < least or sum(1 for bar in bars if bar.value) < sheet.few:
        return None
    thing = THINGS[key]
    kind = "line" if by in stats_group.TIMES and len(bars) > 31 else "bar"
    made = {"key": f"{key}-{by}", "title": title, "kind": kind, "by": by, "unit": [thing.one, thing.many], "rows": rows(key, bars, by)}
    if by == "day":
        #: A bar's name is its day, so the chart says once what a bar opens (`opens`) and not its date three times over.
        made |= {"opens": opens(key, None, narrow), "rows": [{"label": row["label"], "value": row["value"]} for row in made["rows"]]}
    return made


def over_time(sheet: Sheet, key: str, noun: str) -> dict | None:
    """The bars a stretch reads best in: its days, its weeks, its months or its years."""
    length = sheet.days
    by = "day" if length <= 31 else "week" if length <= 120 else "month" if length <= 366 * 4 else "year"
    return chart(sheet, key, by, f"{noun} by {by}")


def heat(sheet: Sheet) -> dict | None:
    """Every day as a square. A stretch its own bars can show (31 days or fewer) is drawn in the year that ends with it,
    so the page always has the year it sits in (owner, 2026-12-24); a longer one than a year is its last year."""
    if not sheet.wants("notes-days"):
        return None
    year, start = sheet.period.last - timedelta(days=HEAT_DAYS - 1), began(sheet.desk)
    first = max(sheet.period.first or start or sheet.period.last, year)
    short = (sheet.period.last - first).days < 31
    first = year if short else first
    days = Period(first, sheet.period.last)
    counts = [0] * days.days
    for item in sheet.desk.items("notes", days):
        counts[(item.at.date() - first).days] += 1
    if sum(1 for n in counts if n) < sheet.few:
        return None
    cut = sheet.period.first != first and (start or first) < first
    return {"key": "notes-days", "title": "Notes on each day" + (", the year to then" if short else ", the last year of it" if cut else ""), "from": first.isoformat(), "counts": counts}


def ranking(sheet: Sheet, by: str, title: str) -> dict | None:
    """The most used categories, tags or names, most first; a lone one says nothing a count does not."""
    named = stats_group.NAMES[by]
    if not sheet.wants(named):
        return None
    bars = sheet.bars("notes", by)
    if len(bars) < sheet.few:
        return None
    return {"key": named, "title": title, "kind": "bars", "unit": ["note", "notes"], "rows": rows("notes", bars[: sheet.top], by), "total": len(bars), "opens": opens(named, sheet.period)}


# --- the lists -----------------------------------------------------------------------


def n_of(n: int, unit: str) -> str:
    return f"{n:,} {unit}{'' if n == 1 else 's'}"


def note_list(sheet: Sheet, key: str, title: str, find: Callable[[], list[Item]], side: Callable[[Item], str], least: int = 0) -> dict | None:
    """Notes by name, each with why it is on the list; fewer than `least` (`sheet.few`) is no list."""
    if not sheet.wants(key):
        return None
    found = find()
    if len(found) < (least or sheet.few):
        return None
    named = titles(found, sheet.desk)
    return {"key": key, "title": title, "rows": [{"kind": item.kind, "id": item.id, "title": name or "Untitled", "side": side(item)} for item, name in zip(found, named, strict=True)]}


def most(items: list[Item], rows_shown: int, over: int = 0) -> list[Item]:
    """The heaviest first, the newest of two alike; `over` is the weight that is not worth a row."""
    return sorted((item for item in items if item.weight > over), key=lambda item: (-item.weight, -int(item.id)))[:rows_shown]

