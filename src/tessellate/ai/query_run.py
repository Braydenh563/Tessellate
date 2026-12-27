"""A `query_read.Plan` answered from the rows of `query_kinds`: kept, put in order, counted, added up, averaged or
grouped by plain comparison, so a figure is of the rows and nothing else (L-chat-3660). Reads only."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from statistics import median

from tessellate.ai import event_times, recognise_rules
from tessellate.ai.query_kinds import Book
from tessellate.ai.query_read import Cond, Plan
from tessellate.core import config, ics_zones


@dataclass(frozen=True)
class Found:
    plan: Plan
    rows: list[dict] = field(default_factory=list)
    """What the answer names, in its order."""
    total: int = 0
    """How many rows met what was asked, before a limit."""
    value: float | None = None
    groups: list[tuple[str, float, int]] = field(default_factory=list)
    """(name, figure, rows) of each group."""
    level: int = 0
    """How many more are level with the one that leads."""
    after: dict | None = None
    """The mind map changed after the whiteboard that is named."""


def size_of(value: object) -> float | None:
    """What a value measures: a number itself, a list by how many it holds."""
    if isinstance(value, (list, tuple)):
        return float(len(value))
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _lower(value: object) -> list[str]:
    return [str(v).lower() for v in (value if isinstance(value, (list, tuple)) else [value]) if v not in (None, "")]


def day_of(value: object) -> date | None:
    return value.date() if isinstance(value, datetime) else value if isinstance(value, date) else None


def _text(row: dict, tags: bool) -> str:
    """The words of a thing, and its tags where it is asked what it is about."""
    held = [row.get(k) or "" for k in ("_title", "content", "text", "title", "description", "url", "note", "caption", "ocr_text", "location")]
    return " ".join(str(v) for v in [*held, *(row.get("tags") or () if tags else ())]).lower()


_JOINING = frozenset("the a an my of and or in on for to with our".split())


def _says(row: dict, what: str, *, whole: bool = False, tags: bool = False) -> bool:
    """Every word of it, one or many: "harbor" is in "Harbor's", "train" is not in "training"; `whole`, just as quoted."""
    text = _text(row, tags)
    if whole:
        return bool(re.search(r"(?<!\w)" + r"\W+".join(map(re.escape, what.lower().split())) + r"(?!\w)", text))
    words = [w for w in re.findall(r"[^\W_]+", what.lower()) if w not in _JOINING]
    return bool(words) and all(re.search(rf"(?<!\w){re.escape(w[:-1] if len(w) > 3 and w.endswith('s') else w)}(?:e?s)?(?!\w)", text) for w in words)


def _is(held: object, c: Cond) -> bool:
    values = _lower(held)
    if c.op in ("any", "not"):
        met = any(str(v).lower() in values for v in c.value)  # type: ignore[attr-defined]
        return met if c.op == "any" else not met
    return str(c.value).lower() in values


def _measured(held: object, c: Cond) -> bool:
    got, want = size_of(held) or 0.0, float(c.value)  # type: ignore[arg-type]
    return {"over": got > want, "under": got < want, "least": got >= want, "most": got <= want, "exactly": got == want}[c.op]


def _comes_due(rule: str, at: datetime, first: date, last: date, kept: str | None = None) -> datetime | None:
    """When a repeating reminder falls in the days asked, now or on a later turn (a daily one is due tomorrow too), or
    None. `at` and the answer are the person's clock; `kept` is the zone the repeat is stepped in, when not theirs."""
    mine = config.loaded_user_now().tzinfo
    zone = ics_zones.series_zone(kept, mine)
    at = event_times.across(at, mine, zone) if kept else at
    for _ in range(4000):
        theirs = event_times.across(at, zone, mine) if kept else at
        if theirs.date() > last or recognise_rules.past_end(rule, at.date()):
            return None
        if theirs.date() >= first:
            return theirs
        at = recognise_rules.next_occurrence(rule, at, at.day)
    return None


def _on_its_day(row: dict, conds: list[Cond]) -> dict:
    """A repeating reminder met by a later turn is told on that day, not on the one it was first due."""
    for c in conds:
        if c.key == "due_at" and c.op == "within" and row.get("recurring") and not row.get("done") and isinstance(row.get("due_at"), datetime):
            if at := _comes_due(str(row["recurring"]), row["due_at"], *c.value, kept=row.get("repeat_zone")):  # type: ignore[misc]
                return {**row, "due_at": at}
    return row


def _dated(held: object, c: Cond) -> bool:
    first, last = c.value  # type: ignore[misc]
    if c.op == "month":
        months = {(first.month - 1 + n) % 12 + 1 for n in range((last.year - first.year) * 12 + last.month - first.month + 1)}
        return bool(held) and int(str(held)[-5:-3]) in months
    return any((day := day_of(one)) is not None and first <= day <= last for one in (held if isinstance(held, list) else [held]))


def _gone(held: object, now: datetime) -> bool | None:
    if not isinstance(held, datetime):
        return None
    #: A goal is due on a day, which is not gone until it is over; a reminder is due at a time.
    at = datetime.combine(held.date(), time.max) if held.time() == time.min else held
    return at < now.replace(tzinfo=None)


def _late(row: dict, held: object, c: Cond, now: datetime) -> bool:
    gone = _gone(held, now)
    if gone is None:
        return False
    return gone and not row.get("done") if c.op == "late" else not gone


def _against_due(row: dict, held: object, c: Cond, now: datetime) -> bool:
    done, due = day_of(held), day_of(row.get(str(c.value)))
    return done is not None and due is not None and (done > due) == (c.op == "after")


def _idle(row: dict, held: object, c: Cond, now: datetime) -> bool:
    day = day_of(held)
    return day is None or day < c.value[0]  # type: ignore[index]


def _on_day(row: dict, held: object, c: Cond, now: datetime) -> bool:
    day = day_of(held)
    return day is not None and day.weekday() in c.value  # type: ignore[operator]


def _at_hour(row: dict, held: object, c: Cond, now: datetime) -> bool:
    first, last = c.value  # type: ignore[misc]
    return isinstance(held, datetime) and first <= held.hour < last


def _named(row: dict, held: object, c: Cond, now: datetime) -> bool:
    name = str(held or "").lower().strip(" .?!\"\u201c\u201d\u2026")
    return name.startswith(str(c.value)) if c.op == "starts" else name.endswith(str(c.value))


def _in_days(row: dict, held: object, c: Cond, now: datetime) -> bool:
    if c.key == "due_at" and row.get("recurring") and not row.get("done") and isinstance(held, datetime):
        return _comes_due(str(row["recurring"]), held, *c.value) is not None  # type: ignore[misc]
    return _dated(held, c)


#: Each way a condition holds a row against its value: (row, what the row has there, the condition, now) to yes or no.
_OPS: dict[str, Callable[[dict, object, Cond, datetime], bool]] = {
    "says": lambda row, held, c, now: _says(row, str(c.value), tags=c.key == "about"), "silent": lambda row, held, c, now: not _says(row, str(c.value), tags=c.key == "about"),
    "quotes": lambda row, held, c, now: _says(row, str(c.value), whole=True), "after": _against_due, "by": _against_due, "late": _late, "ahead": _late, "idle": _idle,
    "has": lambda row, held, c, now: bool(held), "true": lambda row, held, c, now: bool(held), "lacks": lambda row, held, c, now: not held, "false": lambda row, held, c, now: not held,
    "weekday": _on_day, "hours": _at_hour, "starts": _named, "ends": _named, "within": _in_days, "month": lambda row, held, c, now: _dated(held, c),
    **dict.fromkeys(("is", "any", "not"), lambda row, held, c, now: _is(held, c)),
}


def met(row: dict, c: Cond, now: datetime) -> bool:
    held = row.get(c.key)
    return _OPS[c.op](row, held, c, now) if c.op in _OPS else _measured(held, c)


def kept(plan: Plan, book: Book) -> list[dict]:
    rows = book.rows(plan.kind)
    if plan.part:
        rows = [r for r in rows if r.get(plan.part.key) == plan.part.value]
    if any(c.key == "updated_at" and c.op in ("within", "after") for c in plan.conds):
        #: "What did I edit lately" is what was changed after it was made: writing a note is no edit of it.
        rows = [r for r in rows if not r.get("created_at") or not r.get("updated_at") or r["updated_at"] - r["created_at"] > timedelta(minutes=1)]
    return [_on_its_day(r, plan.conds) for r in rows if all(met(r, c, book.now) for c in plan.conds)]


def _key(value: object) -> object:
    if isinstance(value, (datetime, date)):
        return value.timestamp() if isinstance(value, datetime) else datetime.combine(value, time()).timestamp()
    sized = size_of(value)
    return sized if sized is not None else str(value).lower()


def ordered(rows: list[dict], key: str, down: bool) -> list[dict]:
    """By the field, one with nothing there last; what is level keeps the order it was made in."""
    have = [r for r in rows if r.get(key) is not None and r.get(key) != ""]
    return [*sorted(have, key=lambda r: _key(r[key]), reverse=down), *(r for r in rows if r.get(key) is None or r.get(key) == "")]  # type: ignore[arg-type,return-value]


_WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()


def _grain(value: object, grain: str) -> tuple[object, str] | None:
    day = day_of(value)
    if day is None:
        return None
    if grain == "weekday":
        return day.weekday(), _WEEKDAYS[day.weekday()]
    if grain == "year":
        return day.year, str(day.year)
    if grain == "month":
        return (day.year, day.month), f"{day:%B} {day.year}"
    if grain == "week":
        year, week, _ = day.isocalendar()
        monday = date.fromisocalendar(year, week, 1)
        return monday, f"the week of {monday.day} {monday:%B %Y}"
    return day, f"{day.day} {day:%B %Y}"


def _held(rows: list[dict], group: str) -> dict[object, tuple[str, list[dict]]]:
    """The rows under each value of what they are split by: {its place in order: (its name, the rows)}."""
    grain, _, key = group.rpartition(":")
    if group == "each":
        return {i: (r["_title"], [r]) for i, r in enumerate(rows)}
    held: dict[object, tuple[str, list[dict]]] = {}
    for r in rows:
        value = r.get(key)
        if grain:
            found = _grain(value, grain)
            places = [found] if found else []
        else:
            places = [(str(one or "").lower(), str(one or "")) for one in (value if isinstance(value, list) else [value]) or [""]]
        for at, name in places:
            held.setdefault(at, (name, []))[1].append(r)
    return held


def _grouped(rows: list[dict], plan: Plan) -> list[tuple[str, float, int]]:
    held = _held(rows, plan.group)
    if ":" in plan.group and not plan.sort:
        held = dict(sorted(held.items()))  # type: ignore[type-var]
        return [(name, _figure(found, plan), len(found)) for name, found in held.values()]
    out = [(name, _figure(found, plan), len(found)) for name, found in held.values()]
    out.sort(key=lambda g: (not g[0], -g[1] if plan.down or not plan.sort else g[1], g[0].lower()))
    named = [g for g in out if g[0]]
    #: Those with nothing in the field are said last, and are none of "the top three".
    if plan.limit:
        return named[plan.skip : plan.skip + plan.limit]
    return [*named, *(g for g in out if not g[0])][plan.skip :]


def _figure(rows: list[dict], plan: Plan) -> float:
    if plan.agg == "days":
        from tessellate.ai.query_kinds import KINDS

        return float(len({day_of(r.get(KINDS[plan.kind].when)) for r in rows} - {None}))
    if plan.agg not in ("sum", "average", "median") or not plan.measure:
        return float(len(rows))
    sized = [size_of(r.get(plan.measure)) or 0.0 for r in rows]
    if plan.agg == "median":
        return float(median(sized)) if sized else 0.0
    return sum(sized) if plan.agg == "sum" else sum(sized) / len(sized) if sized else 0.0


def run(plan: Plan, book: Book) -> Found:
    rows = kept(plan, book)
    if plan.agg == "tell":
        rows = [r for r in rows if r["_open"] == plan.name] if plan.name else rows
        return Found(plan, rows[:1], len(rows))
    if plan.group:
        return Found(plan, rows, len(rows), groups=_grouped(rows, plan))
    if plan.agg:
        figure = _figure(rows, plan)
        if plan.agg == "sum" and plan.measure == "links" and plan.kind == "note" and not plan.conds:
            figure /= 2  # a link joins two notes, and is one link
        return Found(plan, ordered(rows, usual_order(plan), True), len(rows), figure)
    if not plan.sort:
        return Found(plan, ordered(rows, usual_order(plan), plan.kind not in ("reminder", "goal") or usual_order(plan) == "done_at"), len(rows))
    return _ranked(rows, plan, book)


def _ranked(rows: list[dict], plan: Plan, book: Book) -> Found:
    """The rows in the order asked, as many as were asked for, and how many are level with the one that leads."""
    if plan.sort == "next_birthday":
        rows = [{**r, "next_birthday": _comes_round(str(r["birthday"]), book.now.date())} for r in rows if r.get("birthday")]
    rows = ordered(rows, plan.sort, plan.down)
    if plan.limit == 1:
        rows = [r for r in rows if r.get(plan.sort) not in (None, "")] or rows
    rows, after = _a_map_after(rows, plan)
    shown = rows[plan.skip : plan.skip + plan.limit if plan.limit else None]  # "skip the first 2" has no count
    level = sum(_key(r.get(plan.sort)) == _key(shown[0].get(plan.sort)) for r in rows) - 1 if shown and plan.limit == 1 else 0
    return Found(plan, shown, len(rows), level=level, after=after)


def _a_map_after(rows: list[dict], plan: Plan) -> tuple[list[dict], dict | None]:
    """ "The last board I edited" is a whiteboard where there is one, and a map changed since is named after it."""
    if (plan.kind, plan.sort, plan.down, plan.limit, plan.skip, plan.part) != ("board", "updated_at", True, 1, 0, None):
        return rows, None
    whiteboards = [r for r in rows if not r["map"]]
    return (whiteboards, rows[0]) if whiteboards and rows[0]["map"] else (rows, None)


def _comes_round(stored: str, today: date) -> date:
    """The next day a birthday falls on: one on 29 February is kept on 1 March where there is none."""
    month, day = int(stored[-5:-3]), int(stored[-2:])
    for year in (today.year, today.year + 1):
        at = date(year, 3, 1) if (month, day) == (2, 29) and year % 4 else date(year, month, day)
        if at >= today:
            return at
    return today


def usual_order(plan: Plan) -> str:
    from tessellate.ai.query_kinds import KINDS

    kind = KINDS[plan.kind]
    if kind.key in ("reminder", "goal") and any(c.key == "done" and c.op == "true" for c in plan.conds):
        return "done_at"
    if any(c.key == "updated_at" and c.op == "within" for c in plan.conds):  # "which boards did I edit in May"
        return "updated_at"
    return "target_date" if plan.kind == "goal" else kind.size if plan.kind in ("tag", "category", "space") else kind.when


def one(plan: Plan, book: Book) -> dict | None:
    """The single thing a plan's answer was of, for "which note is it in"."""
    if plan.group or plan.sides:
        return None
    found = run(replace(plan, agg="tell") if plan.agg == "tell" else plan, book)
    return found.rows[0] if len(found.rows) == 1 else None
