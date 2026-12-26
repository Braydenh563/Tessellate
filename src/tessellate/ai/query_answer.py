"""One question, or a string of them, answered from the notebook as tables: read, run and said (L-chat-3660). The Chat,
the Ask box and the Statistics page's ask box all call `answer`, so they give one figure."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import query_kinds, query_read, query_run, query_say
from tessellate.ai.query_read import Plan, Unread
from tessellate.ai.query_say import Said


#: What a plan answers with one figure.
FIGURES = frozenset({"count", "days", "sum", "average", "median"})


def plan_of(earlier: Iterable[str], book: query_kinds.Book) -> Plan | None:
    """The last question's plan, each read after the one before it; a question that is none of these ends the string."""
    plan: Plan | None = None
    for asked in earlier:
        got = query_read.read(asked, book, plan)
        plan = got if isinstance(got, Plan) else None
    return plan


def read(question: str, session: Session, now: datetime, earlier: Iterable[str] = ()) -> tuple[Plan | Unread | None, query_kinds.Book]:
    book = query_kinds.book(session, now)
    return query_read.read(question, book, plan_of(earlier, book)), book


def answer(question: str, session: Session, now: datetime, earlier: Iterable[str] = ()) -> Said | Unread | None:
    got, book = read(question, session, now, earlier)
    return query_say.say(got, book) if isinstance(got, Plan) else got


#: What a note's card says of it already; a list of notes asked for by anything else keeps its words.
_ON_A_CARD = {"title", "created_at", "category", "words", "tags", "space"}


def _plain(value: object) -> object:
    return value.isoformat() if isinstance(value, datetime) else value


#: The day a thing was made is the table's own date column.
_KEY = {"created_at": "date"}


def _columns(plan: Plan, kind: query_kinds.Kind, fields: dict[str, query_kinds.Field]) -> list[str]:
    """What is shown beside each name: what was asked about, then what this kind shows by itself."""
    asked = [plan.sort, *(c.key for c in plan.conds if c.op != "lacks"), *plan.tells]
    keys = [*(["created_at"] if kind.key == "note" else []), *(k for k in asked if k not in ("title", "name")), *kind.shows]
    return [k for k in dict.fromkeys(keys) if k in fields and fields[k].type != "dates"]


def result(said: Said, book: query_kinds.Book) -> dict:
    """The answer's rows as plain JSON, in the shape the chat's layouts and the model's `read_records` read."""
    plan, found = said.plan, said.found
    kind = query_kinds.KINDS[plan.kind]
    fields = book.fields(plan.kind)
    out = {"table": f"{kind.key}s", "noun": [kind.one, kind.many], "sentence": said.plain.partition("\n")[0], "total": found.total if found else None, "value": said.value, "agg": plan.agg, "group": plan.group, "groups": [], "columns": [], "rows": []}
    if found is None:
        return out
    if plan.group:
        return {**out, "groups": [{"key": name or "None", "count": n} for name, n, _ in found.groups]}
    keys = _columns(plan, kind, fields)
    headers = {"date": "date", "number": "number", "bytes": "number", "ms": "number"}
    out["columns"] = [{"key": "title", "header": "Name", "type": "text"}, *({"key": _KEY.get(k, k), "header": fields[k].called[0].capitalize(), "type": headers.get(fields[k].type, "text")} for k in keys)]
    listed = found.rows if not plan.agg or plan.agg == "tell" else []
    out["rows"] = [{"title": r["_title"], **{_KEY.get(k, k): _plain(r.get(k)) for k in keys}, "_note": r["id"] if kind.key == "note" else None, "_link": r["_open"]} for r in listed]
    return out


def on_cards(said: Said) -> bool:
    """Whether the notes of a list are better drawn as their cards: nothing was asked of them that a card leaves out."""
    plan, found = said.plan, said.found
    return bool(found and plan.kind == "note" and not plan.agg and not plan.group and len(found.rows) > 1 and {k for k in (plan.sort, *plan.tells, *(c.key for c in plan.conds if c.op != "lacks")) if k} <= _ON_A_CARD)


def these(phrase: str, session: Session, now: datetime) -> tuple[list[int], str] | None:
    """The ids of the notes a phrase describes by their fields ("untagged notes") and how that is said ("with no tag"), None where it
    names them by their words alone, which the search reads better."""
    plan, book = read(phrase, session, now)
    if not isinstance(plan, Plan) or plan.kind != "note" or plan.agg or plan.group or not plan.conds or any(c.op in ("says", "silent") or c.key == "tags" and c.op == "is" for c in plan.conds):
        return None
    return [row["id"] for row in query_run.run(plan, book).rows], " and ".join(c.said for c in plan.conds)
