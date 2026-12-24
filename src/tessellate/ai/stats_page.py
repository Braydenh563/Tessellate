"""The Statistics page's figures, charts and lists for one stretch of days (owner, 2026-12-22), and the things each of
them counts (`listed`).

Everything here is counted by `stats_book.items`, and carries the address of the items it counted (`opens`), so what a
press opens is what the number was made of. A section with nothing in it for these days is one line, and one the
notebook has nothing for at all is not sent. No figure is scored: each is a count, with the count of the days before.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import stats_book, stats_group, stats_period
from tessellate.ai.activity_new import runs
from tessellate.ai.stats_book import THINGS, Item, Narrow
from tessellate.ai.stats_period import ALL, Period
from tessellate.ai.stats_phrase import Desk, opens, question, rows, sentence, size
from tessellate.ai.stats_read import Ask
from tessellate.ai.stats_say import titles

#: A calendar map of days is a year at most: 53 whole weeks, as the dashboard's is.
HEAT_DAYS = 371
#: Bars of a ranking, and the rows of a list, before "show all" opens the rest.
TOP = 8
#: Fewer notes than this by the hour or the weekday is a scatter of ones, not a habit.
ENOUGH = 8
#: A subject is rising or falling when its notes moved by this many.
MOVED = 2


@dataclass
class Sheet:
    """One page being counted: the desk, its period and the one before it, if the notebook reaches back that far."""

    desk: Desk
    period: Period
    back: Period | None

    def n(self, key: str, narrow: Narrow = Narrow(), period: Period | None = None) -> int:
        return self.desk.count(key, period or self.period, narrow)

    def figure(self, key: str, label: str, narrow: Narrow = Narrow()) -> dict:
        n = self.n(key, narrow)
        return _figure(self.desk, key, label, n, self.period, narrow, self.desk.count(key, self.back, narrow) if self.back else None)

    def standing(self, key: str, label: str) -> dict:
        """How things stand now, whatever days the page is on: nothing to set it against."""
        whole = stats_period.named(ALL, self.desk.today)
        return {**_figure(self.desk, key, label, self.desk.count(key, whole), whole, Narrow(), None), "standing": True}

    def bars(self, key: str, by: str, narrow: Narrow = Narrow(), period: Period | None = None) -> list[stats_group.Bar]:
        return stats_group.grouped(self.desk.book, self.desk.session, key, period or self.period, narrow, by, self.desk.first_day)


def _figure(desk: Desk, key: str, label: str, n: int, period: Period, narrow: Narrow, before: int | None) -> dict:
    thing = THINGS[key]
    one, _, many = label.partition("|")
    return {
        "key": key, "label": one if n == 1 or not many else many, "value": n, "before": before, "opens": opens(key, period, narrow),
        "shown": size(n) if thing.measure == "bytes" else "", "shown_before": size(before) if thing.measure == "bytes" and before else "",
        "said": f"{sentence(desk, key, period, narrow, n)}.",
    }


def page(session: Session, now: datetime, period: Period, first_day: int = 0, whole: bool = True) -> dict:
    """What the page draws for `period`; without `whole`, its headline and the ask box's starters."""
    desk = Desk(stats_book.book(session, now), session, now, first_day)
    sheet = Sheet(desk, period, _reaches_back(desk, period))
    sections = [made for key, title, thing_keys, build in (_SECTIONS if whole else ()) if (made := _section(sheet, key, title, thing_keys, build))]
    return {
        "period": {
            "from": period.first.isoformat() if period.first else "", "to": period.last.isoformat(), "since": (_began(desk) or desk.today).isoformat(),
            "days": stats_period.span_words(period, desk.today) if period.grain != ALL else _since(desk),
            "against": stats_period.against_words(period, desk.today, first_day) if sheet.back else "",
        },
        "headline": _headline(sheet),
        "sections": sections,
        "archived": desk.book.archived,
        "ask": starters(desk, period),
    }


def _reaches_back(desk: Desk, period: Period) -> Period | None:
    """The days before, where there was a notebook then: "up from 0" of a notebook not begun is not a change."""
    back = period.before() if period.grain != ALL else None
    began = _began(desk)
    return back if back and began and began <= back.last else None


def _began(desk: Desk) -> date | None:
    return min((item.at.date() for item in desk.book.all("notes") if item.at), default=None)


def _since(desk: Desk) -> str:
    began = _began(desk)
    return f"Since {stats_period.day_words(began)}" if began else ""


def _worth(figures: Iterable[dict]) -> list[dict]:
    """The figures with something to say: a nothing that was nothing before is left out."""
    return [one for one in figures if one["value"] or one["before"]]


#: What each count is called under its number: "one|many".
_HEAD = (
    ("notes", "note|notes"), ("words", "word written|words written"), ("days", "day written on|days written on"),
    ("words_added", "word added to older notes|words added to older notes"), ("links", "link made|links made"),
    ("reminders_done", "reminder done|reminders done"),
)


def _headline(sheet: Sheet) -> list[dict]:
    made = [sheet.figure(key, label) for key, label in _HEAD]
    return [made[0], *_worth(made[1:])] if sheet.desk.book.all("notes") else _worth(made)


def _section(sheet: Sheet, key: str, title: str, things: tuple[str, ...], build) -> dict | None:  # noqa: ANN001
    """One section, or None where the notebook has none of what it is about."""
    if not any(sheet.desk.items(thing, None) for thing in things):
        return None
    figures, charts, lists = build(sheet)
    out = {"key": key, "title": title, "figures": _worth(figures), "charts": [c for c in charts if c], "lists": [one for one in lists if one]}
    out["note"] = "" if out["figures"] or out["charts"] or out["lists"] else "Nothing here for these days."
    return out


# --- the charts --------------------------------------------------------------------


def _chart(sheet: Sheet, key: str, by: str, title: str, narrow: Narrow = Narrow(), least: int = 3) -> dict | None:
    """One count over time or the clock, where there is a shape to see: three marks or more and two of them not empty."""
    bars = sheet.bars(key, by, narrow)
    if len(bars) < least or sum(1 for bar in bars if bar.value) < 2:
        return None
    thing = THINGS[key]
    kind = "line" if by in stats_group.TIMES and len(bars) > 31 else "bar"
    chart = {"key": f"{key}-{by}", "title": title, "kind": kind, "by": by, "unit": [thing.one, thing.many], "rows": rows(key, bars, by)}
    if by == "day":
        #: A bar's name is its day, so the chart says once what a bar opens (`opens`) and not its date three times over.
        chart |= {"opens": opens(key, None, narrow), "rows": [{"label": row["label"], "value": row["value"]} for row in chart["rows"]]}
    return chart


def _over_time(sheet: Sheet, key: str, noun: str) -> dict | None:
    """The bars a stretch reads best in: its days, its weeks, its months or its years."""
    first = sheet.period.first or _began(sheet.desk) or sheet.period.last
    length = (sheet.period.last - first).days + 1
    by = "day" if length <= 31 else "week" if length <= 120 else "month" if length <= 366 * 4 else "year"
    return _chart(sheet, key, by, f"{noun} by {by}")


def _heat(sheet: Sheet) -> dict | None:
    """Every day as a square. A stretch its own bars can show (31 days or fewer) is drawn in the year that ends with it,
    so the page always has the year it sits in (owner, 2026-12-24); a longer one than a year is its last year."""
    year = sheet.period.last - timedelta(days=HEAT_DAYS - 1)
    first = max(sheet.period.first or _began(sheet.desk) or sheet.period.last, year)
    short = (sheet.period.last - first).days < 31
    first = year if short else first
    days = Period(first, sheet.period.last)
    counts = [0] * days.days
    for item in sheet.desk.items("notes", days):
        counts[(item.at.date() - first).days] += 1
    if sum(1 for n in counts if n) < 2:
        return None
    cut = sheet.period.first != first and (_began(sheet.desk) or first) < first
    return {"key": "notes-days", "title": "Notes on each day" + (", the year to then" if short else ", the last year of it" if cut else ""), "from": first.isoformat(), "counts": counts}


def _ranking(sheet: Sheet, by: str, title: str) -> dict | None:
    """The most used categories, tags or names, most first; a lone one says nothing a count does not."""
    bars = sheet.bars("notes", by)
    if len(bars) < 2:
        return None
    named = stats_group.NAMES[by]
    return {"key": named, "title": title, "kind": "bars", "unit": ["note", "notes"], "rows": rows("notes", bars[:TOP], by), "total": len(bars), "opens": opens(named, sheet.period)}


# --- the sections -------------------------------------------------------------------

Built = tuple[list[dict], list[dict | None], list[dict | None]]


def _run(sheet: Sheet) -> list[dict]:
    """The longest run of days with a note, and the one going now if it is not that one."""
    days = {item.at.date() for item in sheet.desk.items("notes", sheet.period) if item.at}
    spans = [Period(first, last) for first, last in runs(days)]
    best = max(spans, key=lambda one: (one.days, one.last), default=None)
    if best is None or best.days < 2:
        return []
    now = next((one for one in spans if (sheet.desk.today - one.last).days <= 1 and one != best and one.days > 1), None)
    named = [("run", "days in a row, the longest", best)] + ([("run_now", "days in a row now", now)] if now else [])
    return [{**_figure(sheet.desk, "days", label, one.days, one, Narrow(), None), "key": key} for key, label, one in named]


def _overview(sheet: Sheet) -> Built:
    """The page at a glance: the year's days, and the share each category has (`share`: drawn as a ring beside its bars)."""
    shares = _ranking(sheet, "category", "Categories")
    if shares:
        shares |= {"share": True, "whole": sheet.n("notes")}
    return _run(sheet), [_heat(sheet), shares], []


def _writing(sheet: Sheet) -> Built:
    charts = [_over_time(sheet, "notes", "Notes"), _over_time(sheet, "words", "Words written")]
    if len(sheet.desk.items("notes", sheet.period)) >= ENOUGH:
        charts += [_chart(sheet, "notes", "weekday", "Notes by day of the week"), _chart(sheet, "notes", "hour", "Notes by time of day")]
    figures = [sheet.figure("edited", "note edited|notes edited")]
    longest = sorted(sheet.desk.items("notes", sheet.period), key=lambda item: (-item.weight, item.id))[:3]
    return figures, charts, [_notes_list(sheet, "Longest notes", longest, "word")]


def _notes_list(sheet: Sheet, title: str, found: list[Item], unit: str) -> dict | None:
    if len(found) < 2:
        return None
    named = titles(found, sheet.desk.session)
    return {"title": title, "rows": [{"kind": item.kind, "id": item.id, "title": name or "Untitled", "side": _n_of(item.weight, unit)} for item, name in zip(found, named, strict=True)]}


def _n_of(n: int, unit: str) -> str:
    return f"{n:,} {unit}{'' if n == 1 else 's'}"


def _subjects(sheet: Sheet) -> Built:
    figures = [sheet.figure("categories", "category|categories"), sheet.figure("tags", "tag|tags"), sheet.figure("people", "person named|people named"),
               sheet.figure("places", "place named|places named"), sheet.figure("untagged", "note with no tag|notes with no tag")]
    charts = [_ranking(sheet, by, title) for by, title in (("tag", "Tags"), ("person", "People"), ("place", "Places"))]
    return figures, charts, [_moved(sheet, 1, "Written about more"), _moved(sheet, -1, "Written about less")]


def _moved(sheet: Sheet, way: int, title: str) -> dict | None:
    """Categories and tags with more notes than in the days before, or fewer, the most moved first."""
    if sheet.back is None:
        return None
    found = []
    for by in ("category", "tag"):
        now, then = ({bar.label: bar for bar in sheet.bars("notes", by, period=one)} for one in (sheet.period, sheet.back))
        for name in now.keys() | then.keys():
            a, b = (side[name].value if name in side else 0 for side in (now, then))
            if (a - b) * way >= MOVED:
                narrow = (now.get(name) or then[name]).narrow
                found.append((-abs(a - b), name.casefold(), {"title": name, "by": by, "value": a, "before": b, "opens": opens("notes", sheet.period, narrow)}))
    return {"title": title, "moved": True, "rows": [row for *_, row in sorted(found, key=lambda one: one[:2])][:5]} if found else None


def _joined(sheet: Sheet) -> Built:
    figures = [sheet.figure("linked", "note with a link|notes with a link"), sheet.figure("unlinked", "note with no link|notes with no link")]
    most = sorted((i for i in sheet.desk.items("linked", sheet.period) if i.weight > 1), key=lambda item: (-item.weight, item.id))[:5]
    return figures, [], [_notes_list(sheet, "Most linked", most, "link")]


def _doing(sheet: Sheet) -> Built:
    figures = [
        sheet.figure("reminders", "reminder made|reminders made"), sheet.figure("reminders_on_time", "done on time"), sheet.figure("reminders_late", "done late"),
        sheet.standing("reminders_open", "open now"), sheet.standing("reminders_overdue", "overdue now"),
        sheet.figure("tasks_done", "task ticked|tasks ticked"), sheet.figure("tasks_open", "task still open|tasks still open"),
        sheet.figure("goals", "goal set|goals set"), sheet.figure("goals_done", "goal finished|goals finished"), sheet.figure("steps_done", "goal step done|goal steps done"),
        sheet.figure("promises", "promise recorded|promises recorded"), sheet.figure("promises_kept", "promise kept|promises kept"),
    ]
    return figures, [_over_time(sheet, "reminders_done", "Reminders done")], []


def _things(sheet: Sheet) -> Built:
    named = (("documents", "document|documents"), ("code", "code file|code files"), ("boards", "board|boards"), ("maps", "mind map|mind maps"), ("pictures", "picture|pictures"),
             ("files", "file|files"), ("recordings", "recording|recordings"), ("minutes", "minute recorded|minutes recorded"), ("chats", "chat|chats"))
    return [sheet.figure(key, label) for key, label in named], [], []


def _space(sheet: Sheet) -> Built:
    """What the pictures, files and recordings take, and the largest of them."""
    largest = sorted(sheet.desk.items("storage", sheet.period), key=lambda item: (-item.weight, str(item.id)))[:5]
    listed = [{"kind": item.kind, "id": item.id, "title": item.title, "side": size(item.weight)} for item in largest if item.weight]
    return [sheet.figure("storage", "of pictures, files and recordings")], [], [{"title": "Largest", "rows": listed} if len(listed) > 1 else None]


#: Key, title, the things it is about (none of them in the notebook: no section), and what builds it.
_SECTIONS = (
    ("overview", "At a glance", ("notes",), _overview),
    ("writing", "Writing", ("notes",), _writing),
    ("subjects", "What it is about", ("notes",), _subjects),
    ("links", "How it is connected", ("links",), _joined),
    ("doing", "Reminders, tasks and goals", ("reminders", "tasks_open", "tasks_done", "goals", "promises"), _doing),
    ("things", "Documents, boards and files", ("documents", "code", "boards", "maps", "pictures", "files", "recordings", "chats"), _things),
    ("space", "Storage", ("storage",), _space),
)


# --- what a figure opens --------------------------------------------------------------

LISTED = 50


def listed(session: Session, now: datetime, key: str, period: Period, narrow: Narrow, first_day: int = 0, offset: int = 0) -> dict:
    """The items one figure counted, newest first, in pages: the list `value` and `total` are of."""
    desk = Desk(stats_book.book(session, now), session, now, first_day)
    found = desk.items(key, period, narrow)
    thing = THINGS[key]
    shown = _newest(found) if found and found[0].kind not in _DRAWN else found[::-1] if key == "days" else found
    part = shown[offset : offset + LISTED]
    named = titles(part, session)
    n = stats_book.value(thing, found)
    return {
        "total": len(found), "value": n, "said": f"{sentence(desk, key, period, narrow, n)}.", "more": offset + len(part) < len(found),
        "rows": [_row(item, name, key, period, narrow) for item, name in zip(part, named, strict=True)],
    }


#: The kinds that are read out of notes and open those notes, and the narrowing each is.
_DRAWN = {"tag": "tag", "category": "category", "name": "name", "day": ""}


def _newest(found: list[Item]) -> list[Item]:
    return sorted(found, key=lambda item: (item.at is not None, item.at.timestamp() if item.at else 0), reverse=True)


def _row(item: Item, title: str, key: str, period: Period, narrow: Narrow) -> dict:
    row = {"kind": item.kind, "id": item.id, "note": item.note, "title": title or "Untitled", "at": item.at.isoformat() if item.at else "", "side": ""}
    if item.kind == "day":
        day = date.fromisoformat(str(item.id))
        return {**row, "title": "", "side": _n_of(item.weight, "note"), "opens": opens("notes", Period(day, day, "day"), narrow)}
    if item.kind in _DRAWN:
        return {**row, "side": _n_of(item.weight, "note"), "opens": {**opens("notes", period, narrow), _DRAWN[item.kind]: str(item.id)}}
    said = {"words": lambda: _n_of(item.weight, "word"), "bytes": lambda: size(item.weight), "minutes": lambda: _n_of(round(item.weight / 60000), "minute")}
    side = said.get(THINGS[key].measure)
    return {**row, "side": side() if side else _n_of(item.weight, "link") if key == "linked" else ""}


# --- questions to begin with -------------------------------------------------------------


def questions(session: Session, now: datetime, first_day: int = 0) -> list[str]:
    """`starters` for the ask box alone, after a question it could not read."""
    return starters(Desk(stats_book.book(session, now), session, now, first_day), stats_period.named("month", now.date(), first_day))


def starters(desk: Desk, period: Period) -> list[str]:
    """Up to four questions this notebook has an answer for, from what is in it: said so the reader reads them back."""
    notes = desk.items("notes", None)
    if len(notes) < 2:
        return []
    today, year = desk.today, stats_period.named("year", desk.today)
    asks = []
    month = stats_period.named("month", today)
    if desk.count("notes", month) and desk.count("notes", month.before()):
        asks.append(Ask(op="compare", periods=(month, stats_period.unit_before(month))))
    asks.append(Ask(op="end", by="weekday", periods=(year,)) if desk.count("notes", year) >= ENOUGH else Ask(op="longest"))
    if quiet := _quiet_category(desk):
        asks.append(Ask(op="last", since=True, narrows=(Narrow(category=quiet),)))
    if desk.items("reminders_done", None):
        asks.append(Ask(things=("reminders_done",)))
    tags = desk.items("tags", None)
    if tags and tags[0].weight > 2:
        asks.append(Ask(narrows=(Narrow(tag=str(tags[0].id)),)))
    return [question(ask, today, desk.first_day) for ask in asks[:4]]


def _quiet_category(desk: Desk) -> str:
    """The category with three notes or more that has gone longest without one."""
    last: dict[str, datetime] = {}
    held: dict[str, int] = {}
    for item in desk.items("notes", None):
        name = desk.book.facts[item.id].category
        held[name] = held.get(name, 0) + 1
        if item.at:
            last[name] = max(item.at, last.get(name, item.at))
    kept = [(at, name) for name, at in last.items() if held[name] > 2 and name != stats_book.UNCATEGORISED and (desk.now - at).days > 13]
    return min(kept)[1] if kept else ""
