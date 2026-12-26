"""The Statistics page for one stretch of days (owner, 2026-12-22 and 2026-12-26), and the things each of its figures
counts (`listed`): what it says first (`stats_lead.py`), then a part for each question a person asks of it: when, how
much, about what, what is growing, how it is connected, what is finished.

Everything here is counted by `stats_book.items`, and carries the address of the items it counted (`opens`), so what a
press opens is what the number was made of. The dashboard's widgets read the same keys of the same builders
(`stats_widgets.py`). A part with nothing in it for these days is one line, and one the notebook has nothing for at all
is not sent. No figure is scored: each is a count, with the count of the days before.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import stats_book, stats_lead, stats_period
from tessellate.ai.activity_new import runs
from tessellate.ai.stats_book import THINGS, Item, Narrow
from tessellate.ai.stats_lead import ENOUGH
from tessellate.ai.stats_period import ALL, Period
from tessellate.ai.stats_phrase import Desk, opens, question, sentence, size
from tessellate.ai.stats_read import Ask
from tessellate.ai.stats_say import titles
from tessellate.ai.stats_sheet import Sheet, began, best_day, chart, figure, heat, most, n_of, note_list, over_time, plain, ranking, share, words_a_day

#: A subject is rising or falling when its notes moved by this many.
MOVED = 2
#: A category is left alone when it has this many notes or more and none for this many days.
QUIET_NOTES, QUIET_DAYS = 3, 30


def page(session: Session, now: datetime, period: Period, first_day: int = 0, whole: bool = True) -> dict:
    """What the page draws for `period`; without `whole`, its headline and the ask box's starters."""
    desk = Desk(stats_book.book(session, now), session, now, first_day)
    sheet = Sheet(desk, period, _reaches_back(desk, period))
    return {
        "period": {
            "from": period.first.isoformat() if period.first else "", "to": period.last.isoformat(), "since": (began(desk) or desk.today).isoformat(),
            "days": stats_period.span_words(period, desk.today) if period.grain != ALL else _since(desk),
            "against": stats_period.against_words(period, desk.today, first_day) if sheet.back else "",
        },
        "say": stats_lead.lead(sheet),
        "headline": headline(sheet),
        "sections": sections(sheet) if whole else [],
        "archived": desk.book.archived,
        "ask": starters(desk, period),
    }


def _reaches_back(desk: Desk, period: Period) -> Period | None:
    """The days before, where there was a notebook then: "up from 0" of a notebook not begun is not a change."""
    back, start = period.before() if period.grain != ALL else None, began(desk)
    return back if back and start and start <= back.last else None


def _since(desk: Desk) -> str:
    start = began(desk)
    return f"Since {stats_period.day_words(start)}" if start else ""


def _worth(figures: Iterable[dict | None]) -> list[dict]:
    """The figures with something to say: a nothing that was nothing before is left out."""
    return [one for one in figures if one and (one["value"] or one["before"])]


#: What each count is called beside its number: "one|many".
_HEAD = (
    ("notes", "note|notes"), ("words", "word written|words written"), ("days", "day written on|days written on"),
    ("words_added", "word added to older notes|words added to older notes"), ("links", "link made|links made"),
    ("reminders_done", "reminder done|reminders done"),
)


def headline(sheet: Sheet) -> list[dict]:
    made = [sheet.figure(key, label) for key, label in _HEAD]
    return [one for one in made[:1] if one and sheet.desk.book.all("notes")] + _worth(made[1:])


def sections(sheet: Sheet) -> list[dict]:
    """The parts of the page the notebook has something for."""
    return [made for key, title, things, build in _SECTIONS if (made := _section(sheet, key, title, things, build))]


Built = tuple[list[stats_lead.Part], list[dict | None], list[dict | None], list[dict | None]]


def _section(sheet: Sheet, key: str, title: str, things: tuple[str, ...], build: Callable[[Sheet], Built]) -> dict | None:
    """One part, or None where the notebook has none of what it is about."""
    if not any(sheet.desk.items(thing, None) for thing in things):
        return None
    say, figures, charts, lists = build(sheet)
    out = {"key": key, "title": title, "say": say, "figures": _worth(figures), "charts": [c for c in charts if c], "lists": [one for one in lists if one]}
    out["note"] = "" if out["figures"] or out["charts"] or out["lists"] else "Nothing here for these days."
    if out["note"]:
        out["say"] = []
    return out


def _line(sheet: Sheet, say: Callable[[Sheet], list[stats_lead.Part]]) -> list[stats_lead.Part]:
    """A part's words, on the page alone: a widget's few figures are read without them."""
    return say(sheet) if sheet.only is None else []


# --- when ----------------------------------------------------------------------------


def _run(sheet: Sheet, name: str, label: str, now: bool = False) -> dict | None:
    """The longest run of days with a note, or the one going now: whatever days the page is on, and not ended by a day
    that is not over, so nothing written yet today does not break it."""
    if not sheet.wants(name):
        return None
    days = sheet.desk.items("notes", None if now else sheet.period)
    spans = [Period(first, last) for first, last in runs({item.at.date() for item in days if item.at})]
    if now:
        spans = [one for one in spans if (sheet.desk.today - one.last).days <= 1]
    best = max(spans, key=lambda one: (one.days, one.last), default=None)
    if best is None or not now and best.days < sheet.few:
        return None
    return {**figure(sheet.desk, "days", label, best.days, best, Narrow(), None), "key": name, "standing": now}


def _when(sheet: Sheet) -> Built:
    figures = [_run(sheet, "run_now", "day in a row now|days in a row now", now=True), _run(sheet, "run", "day in a row, the longest|days in a row, the longest"),
               best_day(sheet, "notes", "busiest", "the busiest day")]
    charts = [heat(sheet)]
    if len(sheet.notes()) >= ENOUGH:
        charts += [chart(sheet, "notes", "weekday", "Notes by day of the week"), chart(sheet, "notes", "hour", "Notes by time of day")]
    return _line(sheet, stats_lead.when), figures, charts, []


# --- how much ------------------------------------------------------------------------


def _writing(sheet: Sheet) -> Built:
    figures = [words_a_day(sheet), best_day(sheet, "words", "best_day", "the fullest day"), sheet.figure("edited", "note edited|notes edited")]
    longest = note_list(sheet, "longest", "Longest notes", lambda: most(sheet.notes(), 3), lambda item: n_of(item.weight, "word"))
    return [], figures, [over_time(sheet, "words", "Words written"), over_time(sheet, "notes", "Notes")], [longest]


# --- about what ----------------------------------------------------------------------


def _subjects(sheet: Sheet) -> Built:
    figures = [sheet.figure("categories", "category|categories"), sheet.figure("tags", "tag|tags"), sheet.figure("people", "person named|people named"),
               sheet.figure("places", "place named|places named"), sheet.figure("untagged", "note with no tag|notes with no tag")]
    shares = ranking(sheet, "category", "Categories")
    if shares:  # drawn as a ring beside its bars: a note has one category, so these are parts of a whole
        shares |= {"share": True, "whole": sheet.n("notes")}
    return _line(sheet, stats_lead.subjects), figures, [shares, *(ranking(sheet, by, title) for by, title in (("tag", "Tags"), ("person", "People"), ("place", "Places")))], []


# --- what is growing, and what is left alone -------------------------------------------


def _growing(sheet: Sheet) -> Built:
    moved = {way: _moved(sheet, way) for way in (1, -1)}
    lists = [{"key": f"moved{way}", "title": title, "moved": True, "rows": moved[way]} if moved[way] else None for way, title in ((1, "Written about more"), (-1, "Written about less"))]
    opened = note_list(sheet, "opened", "Opened most", lambda: most(sheet.desk.items("opened", sheet.period), sheet.top), lambda item: n_of(item.weight, "time"))
    used = note_list(sheet, "used", "Come back to most, in all", lambda: most(sheet.desk.items("used", None), sheet.top), lambda item: n_of(item.weight, "time"))
    return _line(sheet, lambda one: stats_lead.grew(one, moved)), [sheet.standing("to_check", "filing to check|filings to check")], [], [*lists, _quiet(sheet), opened, used]


def _moved(sheet: Sheet, way: int) -> list[dict]:
    """Categories and tags with more notes than in the days before, or fewer, the most moved first."""
    if sheet.back is None or not sheet.wants("moved"):
        return []
    found = []
    for by in ("category", "tag"):
        now, then = ({bar.label: bar for bar in sheet.bars("notes", by, period=one)} for one in (sheet.period, sheet.back))
        for name in now.keys() | then.keys():
            a, b = (side[name].value if name in side else 0 for side in (now, then))
            if (a - b) * way >= MOVED:
                narrow = (now.get(name) or then[name]).narrow
                found.append((-abs(a - b), name.casefold(), {"title": name, "by": by, "value": a, "before": b, "opens": opens("notes", sheet.period, narrow)}))
    return [row for *_, row in sorted(found, key=lambda one: one[:2])][:5]


def _quiet(sheet: Sheet) -> dict | None:
    """The categories with nothing new for a month or more, the longest first: what is left alone, as of today."""
    if not sheet.wants("quiet"):
        return None
    whole, rows = stats_period.named(ALL, sheet.desk.today), []
    for at, name, n in quiet_categories(sheet.desk, QUIET_NOTES, QUIET_DAYS)[:5]:
        said = f"{n_of(n, 'note')}, the last on {stats_period.day_words(at.date(), at.year != sheet.desk.today.year)}"
        rows.append({"title": name, "side": said, "value": n, "opens": opens("notes", whole, Narrow(category=name))})
    return {"key": "quiet", "title": "Nothing new for a month", "rows": rows} if rows else None


# --- how it is connected ---------------------------------------------------------------


def _joined(sheet: Sheet) -> Built:
    whole = stats_period.named(ALL, sheet.desk.today)
    linked, notes = (sheet.n(key, period=whole) for key in ("linked", "notes"))
    percent = share(linked, notes)
    figures = [
        {**plain("connected", "of all notes have a link", percent, f"{percent}% of all your notes have a link.", shown=f"{percent}%"), "standing": True} if sheet.wants("connected") else None,
        sheet.figure("linked", "note with a link|notes with a link"), sheet.figure("unlinked", "note with no link|notes with no link"),
        sheet.standing("loose", "note with no link and no tag|notes with no link and no tag"),
    ]
    hubs = note_list(sheet, "most_linked", "Most linked", lambda: most(sheet.desk.items("linked", sheet.period), sheet.top, over=sheet.few - 1), lambda item: n_of(item.weight, "link"))
    loose = note_list(sheet, "loose_oldest", "No link and no tag the longest", lambda: sheet.desk.items("loose", None)[:3], _day_of(sheet))
    return _line(sheet, stats_lead.connected), figures, [], [hubs, loose]


def _day_of(sheet: Sheet) -> Callable[[Item], str]:
    return lambda item: stats_period.day_words(item.at.date(), item.at.year != sheet.desk.today.year) if item.at else ""


# --- what is finished --------------------------------------------------------------------


def _doing(sheet: Sheet) -> Built:
    figures = [
        sheet.figure("reminders_done", "reminder done|reminders done"), sheet.figure("reminders_on_time", "done on time"), sheet.figure("reminders_late", "done late"),
        sheet.figure("reminders", "reminder made|reminders made"), sheet.standing("reminders_open", "reminder open now|reminders open now"),
        sheet.standing("reminders_overdue", "overdue now"), sheet.standing("reminders_due", "reminder due today|reminders due today", Period(sheet.desk.today, sheet.desk.today, "day"), "reminders_today"),
        sheet.figure("tasks_done", "task ticked|tasks ticked"), sheet.standing("tasks_open", "task open now|tasks open now"),
        sheet.figure("goals_done", "goal finished|goals finished"), sheet.figure("steps_done", "goal step done|goal steps done"), sheet.figure("goals", "goal set|goals set"),
        sheet.figure("promises_kept", "promise kept|promises kept"), sheet.figure("promises", "promise recorded|promises recorded"),
        sheet.standing("cards_due", "review card due now|review cards due now"), sheet.standing("cards", "review card in all|review cards in all"),
    ]
    return _line(sheet, stats_lead.finished), figures, [over_time(sheet, "reminders_done", "Reminders done")], [_goals(sheet), _left(sheet)]


def _goals(sheet: Sheet) -> dict | None:
    """The goals still open, each with how many of its steps are done, as its card says it."""
    if not sheet.wants("goals_open"):
        return None
    rows = []
    for item in reversed(sheet.desk.items("goals_open", None)):
        far = sheet.desk.book.progress[item.id]
        said = f"{far['done']:,} of {far['total']:,} done" if far["total"] else "No steps yet"
        rows.append({"kind": "goal", "id": item.id, "title": item.title, "percent": far["percent"], "side": said})
    return {"key": "goals_open", "title": "Goals still open", "rows": rows[: sheet.top], "total": len(rows)} if rows else None


def _left(sheet: Sheet) -> dict | None:
    """The notes with boxes still to tick, the closest to finished first: a list with one box left is the one worth
    showing, not the one barely started."""
    if not sheet.wants("unfinished"):
        return None
    left, done = (Counter(item.id for item in sheet.desk.items(key, None) if item.kind == "note") for key in ("tasks_open", "tasks_done"))
    notes = {item.id: item for item in sheet.desk.items("notes", None) if item.id in left}
    ranked = sorted(notes.values(), key=lambda item: (left[item.id], -done[item.id], -int(item.id)))[: sheet.top]
    return note_list(sheet, "unfinished", "Notes with tasks left", lambda: ranked, lambda item: f"{left[item.id]:,} left of {left[item.id] + done[item.id]:,}", least=1)


# --- the rest --------------------------------------------------------------------------


def _things(sheet: Sheet) -> Built:
    named = (("documents", "document|documents"), ("code", "code file|code files"), ("boards", "board|boards"), ("maps", "mind map|mind maps"), ("pictures", "picture|pictures"),
             ("files", "file|files"), ("recordings", "recording|recordings"), ("minutes", "minute recorded|minutes recorded"), ("chats", "chat|chats"))
    return [], [sheet.figure(key, label) for key, label in named], [], []


def _space(sheet: Sheet) -> Built:
    """What the pictures, files and recordings take, and the largest of them."""
    figures = [sheet.figure("storage", "of pictures, files and recordings")]
    held = sheet.desk.items("storage", sheet.period) if sheet.wants("largest") else []
    large = [item for item in sorted(held, key=lambda one: (-one.weight, str(one.id)))[:5] if item.weight]
    listed = [{"kind": item.kind, "id": item.id, "title": item.title, "side": size(item.weight)} for item in large]
    return [], figures, [], [{"key": "largest", "title": "Largest", "rows": listed} if len(listed) > 1 else None]


#: Key, title, the things it is about (none of them in the notebook: no part), and what builds it.
_SECTIONS = (
    ("writing", "How much you write", ("notes",), _writing),
    ("overview", "When you write", ("notes",), _when),
    ("subjects", "What you write about", ("notes",), _subjects),
    ("growing", "Growing and left alone", ("notes",), _growing),
    ("links", "How it is connected", ("notes",), _joined),
    ("doing", "What you finished", ("reminders", "tasks_open", "tasks_done", "goals", "promises", "cards"), _doing),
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
    named = titles(part, desk)
    n = stats_book.value(thing, found)
    return {
        "total": len(found), "value": n, "said": f"{sentence(desk, key, period, narrow, n)}.", "more": offset + len(part) < len(found),
        "rows": [_row(item, name, key, period, narrow) for item, name in zip(part, named, strict=True)],
    }


#: The kinds that are read out of notes and open those notes, and the narrowing each is.
_DRAWN = {"tag": "tag", "category": "category", "name": "name", "day": ""}


#: The things whose items weigh something a row says, and in what.
_WEIGHED = {"linked": "link", "opened": "time", "used": "time"}


def _newest(found: list[Item]) -> list[Item]:
    return sorted(found, key=lambda item: (item.at is not None, item.at.timestamp() if item.at else 0), reverse=True)


def _row(item: Item, title: str, key: str, period: Period, narrow: Narrow) -> dict:
    row = {"kind": item.kind, "id": item.id, "note": item.note, "title": title or "Untitled", "at": item.at.isoformat() if item.at else "", "side": ""}
    if item.kind == "day":
        day = date.fromisoformat(str(item.id))
        return {**row, "title": "", "side": n_of(item.weight, "note"), "opens": opens("notes", Period(day, day, "day"), narrow)}
    if item.kind in _DRAWN:
        return {**row, "side": n_of(item.weight, "note"), "opens": {**opens("notes", period, narrow), _DRAWN[item.kind]: str(item.id)}}
    said = {"words": lambda: n_of(item.weight, "word"), "bytes": lambda: size(item.weight), "minutes": lambda: n_of(round(item.weight / 60000), "minute")}
    side = said.get(THINGS[key].measure)
    return {**row, "side": side() if side else n_of(item.weight, _WEIGHED[key]) if key in _WEIGHED else ""}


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
    if quiet := quiet_categories(desk, 3, 14):
        asks.append(Ask(op="last", since=True, narrows=(Narrow(category=quiet[0][1]),)))
    if desk.items("reminders_done", None):
        asks.append(Ask(things=("reminders_done",)))
    tags = desk.items("tags", None)
    if tags and tags[0].weight > 2:
        asks.append(Ask(narrows=(Narrow(tag=str(tags[0].id)),)))
    return [question(ask, today, desk.first_day) for ask in asks[:4]]


def quiet_categories(desk: Desk, least: int, days: int) -> list[tuple[datetime, str, int]]:
    """The categories with `least` notes or more and none for `days`: (its last note's time, its name, its notes)."""
    last: dict[str, datetime] = {}
    held: dict[str, int] = {}
    for item in desk.items("notes", None):
        name = desk.book.facts[item.id].category
        held[name] = held.get(name, 0) + 1
        if item.at:
            last[name] = max(item.at, last.get(name, item.at))
    kept = [name for name in last if held[name] >= least and name != stats_book.UNCATEGORISED]
    return sorted((last[name], name, held[name]) for name in kept if (desk.now - last[name]).days >= days)
