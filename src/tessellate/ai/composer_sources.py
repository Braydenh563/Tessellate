"""The record sources the query engine reads (L-chat-631): notes, tags, categories, links, goals,
documents and decisions. Money, runs and reminders plug in from their own modules (L-chat-628 to
630) by adding a `composer_records.Source` to `SOURCES`. The interface is `composer_records`'s
docstring; the engine is `composer_query`.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from tessellate.ai import (
    composer_decisions,
    composer_frame,
    composer_money_records,
    composer_reminder_records,
)
from tessellate.ai.composer_records import Column, Fetch, Source

C = Column


def _day(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def _link(note: dict) -> str:
    return f"[**{composer_frame.link_text(note)}**](#/notes/{note.get('id')})"


def _live(fetch: Fetch) -> list[dict]:
    return [n for n in fetch.notes() if not n.get("archived") and not n.get("draft")]


def _note_rows(fetch: Fetch, _today: date) -> list[dict]:
    links: dict[object, int] = {}
    for link in fetch.links():
        for end in (link.get("source"), link.get("target")):
            links[end] = links.get(end, 0) + 1
    out = []
    for n in _live(fetch):
        body = str(n.get("content") or "")
        out.append({"date": _day(n.get("created_at")), "title": composer_frame.name_of(n), "category": n.get("category") or "",
                    "tags": list(n.get("tags") or []), "words": len(body.split()), "edited": _day(n.get("edited_at")),
                    "links": links.get(n.get("id"), 0), "body": body, "_note": n.get("id"), "_link": _link(n)})
    return out


NOTES = Source(
    name="notes", noun=("note", "notes"), names=re.compile(r"\b(?:notes?|entries)\b", re.I), rows=_note_rows,
    columns={"date": C("Date", ("date", "dates", "day", "created", "written", "when"), "date"),
             "title": C("Title", ("title", "titles", "name", "names", "heading"), "text"),
             "category": C("Category", ("category", "categories", "folder", "folders"), "word"),
             "tags": C("Tags", ("tag", "tags"), "list"),
             "words": C("Words", ("words", "word count", "length", "size", "long"), "number"),
             "edited": C("Edited", ("edited", "last edited", "updated", "changed"), "date"),
             "links": C("Links", ("links", "link count", "connections", "linked"), "number")},
    default=("date", "title"), label="title", link="title", measure="words", text=("title", "body", "tags", "category"))


def _counted_by(fetch: Fetch, key: str) -> list[dict]:
    seen: dict[str, dict] = {}
    for n in _live(fetch):
        values = n.get(key) or []
        for value in values if isinstance(values, list) else [values]:
            row = seen.setdefault(str(value), {"name": str(value), "notes": 0, "latest": None})
            row["notes"] += 1
            made = _day(n.get("created_at"))
            row["latest"] = max(filter(None, (row["latest"], made)), default=None)
    return list(seen.values())


def _tag_rows(fetch: Fetch, _today: date) -> list[dict]:
    return [{"tag": r["name"], "notes": r["notes"], "latest": r["latest"]} for r in _counted_by(fetch, "tags")]


def _category_rows(fetch: Fetch, _today: date) -> list[dict]:
    return [{"category": r["name"], "notes": r["notes"], "latest": r["latest"]} for r in _counted_by(fetch, "category") if r["name"]]


_COUNTS = {"notes": C("Notes", ("notes", "count", "number of notes", "how many"), "number"),
           "latest": C("Latest", ("latest", "last used", "newest", "date", "when"), "date")}
TAGS = Source(
    name="tags", noun=("tag", "tags"), names=re.compile(r"\btags\b|\btag\b(?! \w+ as)", re.I), rows=_tag_rows,
    columns={"tag": C("Tag", ("tag", "name"), "word"), **_COUNTS}, default=("tag", "notes"), label="tag", rank="notes", when="latest", measure="notes", text=("tag",))
CATEGORIES = Source(
    name="categories", noun=("category", "categories"), names=re.compile(r"\bcategor(?:y|ies)\b|\bfolders?\b", re.I), rows=_category_rows,
    columns={"category": C("Category", ("category", "name", "folder"), "word"), **_COUNTS}, default=("category", "notes"),
    label="category", rank="notes", when="latest", measure="notes", text=("category",))


def _link_rows(fetch: Fetch, _today: date) -> list[dict]:
    names = {n.get("id"): n for n in _live(fetch)}
    out = []
    for link in fetch.links():
        a, b = names.get(link.get("source")), names.get(link.get("target"))
        if a and b:
            out.append({"from": composer_frame.name_of(a), "to": composer_frame.name_of(b), "reason": link.get("reason") or "",
                        "date": _day(link.get("created_at")), "_note": a.get("id"), "_link": _link(b),
                        "_ends": {a.get("id"): composer_frame.name_of(b), b.get("id"): composer_frame.name_of(a)}})
    return out


LINKS = Source(
    name="links", noun=("link", "links"), names=re.compile(r"\blinks\b|\bconnections\b", re.I), rows=_link_rows,
    columns={"from": C("From", ("from", "source"), "text"), "to": C("To", ("to", "target"), "text"),
             "reason": C("Reason", ("reason", "why"), "text"), "date": C("Date", ("date", "made", "when"), "date")},
    default=("from", "to", "reason"), label="to", link="to", text=("from", "to", "reason"))


def _goal_rows(fetch: Fetch, _today: date) -> list[dict]:
    out = []
    for g in fetch.goals():
        items = g.get("items") or []
        out.append({"goal": g.get("title") or "", "kind": g.get("kind") or "", "target": _day(g.get("target_date")),
                    "date": _day(g.get("created_at")), "items": len(items), "left": sum(1 for i in items if not i.get("done")),
                    "progress": g.get("progress"), "done": bool(g.get("done_at")), "open": not g.get("done_at")})
    return out


GOALS = Source(
    name="goals", noun=("goal", "goals"), names=re.compile(r"\bgoals?\b", re.I), rows=_goal_rows,
    columns={"goal": C("Goal", ("goal", "title", "name"), "text"), "target": C("Target", ("target", "target date", "due", "deadline"), "date"),
             "date": C("Set", ("set", "created", "started", "date"), "date"), "items": C("Items", ("items", "steps"), "number"),
             "left": C("Left", ("left", "remaining", "to do"), "number"), "progress": C("Progress", ("progress", "percent"), "text")},
    default=("goal", "target", "left"), label="goal", measure="left", text=("goal",),
    flags={"done": re.compile(r"\b(?:done|achieved|finished|completed|met)\b", re.I), "open": re.compile(r"\b(?:open|unfinished|left|active|current)\b", re.I)})


def _document_rows(fetch: Fetch, _today: date) -> list[dict]:
    return [{"title": d.get("title") or "", "type": d.get("file_type") or "", "date": _day(d.get("created_at")),
             "edited": _day(d.get("updated_at")), "words": d.get("words") or 0} for d in fetch.documents()]


DOCUMENTS = Source(
    name="documents", noun=("document", "documents"), names=re.compile(r"\bdocuments?\b|\bdocs\b", re.I), rows=_document_rows,
    columns={"title": C("Title", ("title", "name"), "text"), "type": C("Type", ("type", "kind", "file type"), "word"),
             "date": C("Made", ("made", "created", "date"), "date"), "edited": C("Edited", ("edited", "updated", "changed"), "date"),
             "words": C("Words", ("words", "length", "size"), "number")},
    default=("title", "type", "edited"), label="title", measure="words", text=("title", "type"))

def _board_rows(fetch: Fetch, _today: date) -> list[dict]:
    return [{"title": b.get("title") or "", "kind": "mind map" if b.get("kind") == "map" else "whiteboard", "date": _day(b.get("created_at")),
             "edited": _day(b.get("updated_at")), "items": b.get("items") or 0, "map": b.get("kind") == "map", "whiteboard": b.get("kind") != "map",
             "_note": b.get("id"), "_link": f"[**{b.get('title') or 'Untitled'}**](#/library/board/{b.get('id')})"} for b in fetch.boards()]


#: Boards (L-chat-636): whiteboards and mind maps, by date, kind and how many cards, sketches and objects each holds.
BOARDS = Source(
    name="boards", noun=("board", "boards"), names=re.compile(r"\b(?:white ?)?boards?\b|\bmind ?maps?\b", re.I), rows=_board_rows,
    columns={"title": C("Board", ("title", "name", "board"), "text"), "kind": C("Kind", ("kind", "type"), "word"),
             "date": C("Made", ("made", "created", "date"), "date"), "edited": C("Edited", ("edited", "updated", "changed"), "date"),
             "items": C("Items", ("items", "cards", "objects", "size"), "number")},
    default=("title", "kind", "items"), label="title", link="title", measure="items", text=("title", "kind"), plain=True, flag_nouns={"map": ("mind map", "mind maps"), "whiteboard": ("whiteboard", "whiteboards")},
    flags={"map": re.compile(r"\bmind ?maps?\b", re.I), "whiteboard": re.compile(r"\bwhite ?boards?\b", re.I)})


#: Every table the engine reads, most specific first: a question naming two picks the one said first.
#: Runs (L-chat-629): the rows `run_records` reads (handed in as `Fetch.runs`), so a sort, a filter, a sum or a group over runs is the
#: engine's clause; `run_query` keeps the run's own words (the fastest by pace, a count, the house lines).
def _run_rows(fetch: Fetch, _today: date) -> list[dict]:
    return fetch.runs()


RUNS = Source(
    name="runs", noun=("run", "runs"), names=re.compile(r"\bruns\b", re.I), rows=_run_rows,
    columns={"date": C("Date", ("date", "dates", "day", "when"), "date"), "distance": C("Km", ("distance", "distances", "km", "how far"), "number", "km"),
             "time": C("Time", ("time", "times", "duration"), "text"), "pace": C("Pace", ("pace", "speed"), "text"),
             "place": C("Place", ("place", "where", "route"), "text"), "note": C("Note", ("note", "notes"), "text")},
    default=("date", "distance", "time"), label="date", link="distance", measure="distance", text=("place", "note"))


SOURCES: list[Source] = [composer_decisions.SOURCE, composer_reminder_records.SOURCE, composer_money_records.SOURCE, RUNS, BOARDS, GOALS, DOCUMENTS, LINKS, TAGS, CATEGORIES, NOTES]
