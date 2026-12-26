"""A `query_read.Plan` answered from the rows of `query_kinds`: kept, put in order, counted, added up, averaged or
grouped by plain comparison, so a figure is of the rows and nothing else (L-chat-3660). Reads only."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from statistics import median

from tessellate.ai import recognise_rules
from tessellate.ai.query_kinds import Book
from tessellate.ai.query_read import Cond, Plan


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


def size_of(value: object) -> float | None:
    """What a value measures: a number itself, a list by how many it holds."""
    if isinstance(value, (list, tuple)):
        return float(len(value))
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _lower(value: object) -> list[str]:
    return [str(v).lower() for v in (value if isinstance(value, (list, tuple)) else [value]) if v not in (None, "")]


def _day(value: object) -> date | None:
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


def _comes_due(rule: str, at: datetime, first: date, last: date) -> bool:
    """Whether a repeating reminder falls in the days asked, now or on a later turn: a daily one is due tomorrow too."""
    for _ in range(4000):
        if at.date() > last or recognise_rules.past_end(rule, at.date()):
            return False
        if at.date() >= first:
            return True
        at = recognise_rules.next_occurrence(rule, at, at.day)
    return False


def _dated(held: object, c: Cond) -> bool:
    first, last = c.value  # type: ignore[misc]
    if c.op == "month":
        months = {(first.month - 1 + n) % 12 + 1 for n in range((last.year - first.year) * 12 + last.month - first.month + 1)}
        return bool(held) and int(str(held)[-5:-3]) in months
    return any((day := _day(one)) is not None and first <= day <= last for one in (held if isinstance(held, list) else [held]))


def met(row: dict, c: Cond, now: datetime) -> bool:
    held = row.get(c.key)
    if c.op in ("says", "silent"):
        return _says(row, str(c.value), tags=c.key == "about") == (c.op == "says")
    if c.op == "quotes":
        return _says(row, str(c.value), whole=True)
    if c.op in ("after", "by"):
        done, due = _day(held), _day(row.get(str(c.value)))
        return done is not None and due is not None and (done > due) == (c.op == "after")
    if c.op in ("lacks", "has"):
        return bool(held) == (c.op == "has")
    if c.op in ("true", "false"):
        return bool(held) == (c.op == "true")
    if c.op in ("late", "ahead"):
        if not isinstance(held, datetime):
            return False
        #: A goal is due on a day, which is not gone until it is over; a reminder is due at a time.
        at = datetime.combine(held.date(), time.max) if held.time() == time.min else held
        gone = at < now.replace(tzinfo=None)
        return not row.get("done") and gone if c.op == "late" else not gone
    if c.op == "idle":
        day = _day(held)
        return day is None or day < c.value[0]  # type: ignore[index]
    if c.op == "weekday":
        day = _day(held)
        return day is not None and day.weekday() in c.value  # type: ignore[operator]
    if c.op == "hours":
        first, last = c.value  # type: ignore[misc]
        return isinstance(held, datetime) and (first <= held.hour < last)
    if c.op in ("starts", "ends"):
        name = str(held or "").lower().strip(" .?!\"\u201c\u201d\u2026")
        return name.startswith(str(c.value)) if c.op == "starts" else name.endswith(str(c.value))
    if c.key == "due_at" and c.op == "within" and row.get("recurring") and not row.get("done") and isinstance(held, datetime):
        return _comes_due(str(row["recurring"]), held, *c.value)  # type: ignore[misc]
    if c.op in ("within", "month"):
        return _dated(held, c)
    return _is(held, c) if c.op in ("is", "any", "not") else _measured(held, c)


def kept(plan: Plan, book: Book) -> list[dict]:
    rows = book.rows(plan.kind)
    if plan.part:
        rows = [r for r in rows if r.get(plan.part.key) == plan.part.value]
    if any(c.key == "updated_at" and c.op in ("within", "after") for c in plan.conds):
        #: "What did I edit lately" is what was changed after it was made: writing a note is no edit of it.
        rows = [r for r in rows if not r.get("created_at") or not r.get("updated_at") or r["updated_at"] - r["created_at"] > timedelta(minutes=1)]
    return [r for r in rows if all(met(r, c, book.now) for c in plan.conds)]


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
    day = _day(value)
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


def _grouped(rows: list[dict], plan: Plan, book: Book) -> list[tuple[str, float, int]]:
    grain, _, key = plan.group.rpartition(":")
    held: dict[object, tuple[str, list[dict]]] = {}
    if plan.group == "each":
        held = {i: (r["_title"], [r]) for i, r in enumerate(rows)}
    elif grain:
        for r in rows:
            if (found := _grain(r.get(key), grain)) is not None:
                held.setdefault(found[0], (found[1], []))[1].append(r)
    else:
        for r in rows:
            value = r.get(key)
            for one in (value if isinstance(value, list) else [value]) or [""]:
                held.setdefault(str(one or "").lower(), (str(one or ""), []))[1].append(r)
    out = [(name, _figure(found, plan), len(found)) for name, found in held.values()]
    if grain and not plan.sort:
        order = sorted(held, key=lambda k: k)  # type: ignore[type-var]
        return [(held[k][0], _figure(held[k][1], plan), len(held[k][1])) for k in order]
    out.sort(key=lambda g: (not g[0], -g[1] if plan.down or not plan.sort else g[1], g[0].lower()))
    named = [g for g in out if g[0]]
    #: Those with nothing in the field are said last, and are none of "the top three".
    return named[plan.skip : plan.skip + plan.limit] if plan.limit else [*named, *(g for g in out if not g[0])]


def _figure(rows: list[dict], plan: Plan) -> float:
    if plan.agg == "days":
        from tessellate.ai.query_kinds import KINDS

        return float(len({_day(r.get(KINDS[plan.kind].when)) for r in rows} - {None}))
    if plan.agg not in ("sum", "average", "median") or not plan.measure:
        return float(len(rows))
    sized = [size_of(r.get(plan.measure)) or 0.0 for r in rows]
    if plan.agg == "median":
        return float(median(sized)) if sized else 0.0
    return sum(sized) if plan.agg == "sum" else sum(sized) / len(sized) if sized else 0.0


def run(plan: Plan, book: Book) -> Found:
    rows = kept(plan, book)
    if plan.agg == "tell":
        rows = [r for r in rows if r["_open"] == plan.name] or rows
        return Found(plan, rows[:1], len(rows))
    if plan.group:
        return Found(plan, rows, len(rows), groups=_grouped(rows, plan, book))
    if plan.agg:
        figure = _figure(rows, plan)
        if plan.agg == "sum" and plan.measure == "links" and plan.kind == "note" and not plan.conds:
            figure /= 2  # a link joins two notes, and is one link
        return Found(plan, ordered(rows, usual_order(plan), True), len(rows), figure)
    if not plan.sort:
        return Found(plan, ordered(rows, usual_order(plan), plan.kind not in ("reminder", "goal") or usual_order(plan) == "done_at"), len(rows))
    if plan.sort == "next_birthday":
        rows = [{**r, "next_birthday": _comes_round(str(r["birthday"]), book.now.date())} for r in rows if r.get("birthday")]
    rows = ordered(rows, plan.sort, plan.down)
    if plan.limit == 1 and any(r.get(plan.sort) not in (None, "") for r in rows):
        rows = [r for r in rows if r.get(plan.sort) not in (None, "")]
    shown = rows[plan.skip : plan.skip + plan.limit] if plan.limit else rows
    level = sum(_key(r.get(plan.sort)) == _key(shown[0].get(plan.sort)) for r in rows) - 1 if shown and plan.limit == 1 else 0
    return Found(plan, shown, len(rows), level=level)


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
    return "target_date" if plan.kind == "goal" else kind.size if plan.kind in ("tag", "category", "space") else kind.when


def one(plan: Plan, book: Book) -> dict | None:
    """The single thing a plan's answer was of, for "which note is it in"."""
    if plan.group or plan.sides:
        return None
    found = run(replace(plan, agg="tell") if plan.agg == "tell" else plan, book)
    return found.rows[0] if len(found.rows) == 1 else None
