"""One thing's edit history, read without a model (L-chat-382): "how many
times did I edit the Harbor roadmap board", "when did I last change the Signup
flow diagram", "what changed in the Harbor launch plan since 1 November".

The thing is named by its title (a note, a board, a mind map or a document);
a kind word ("my budget note") lets part of a title name it. The edits are
read where the app writes them: a note's from the audit log's `edited` rows
(each carries the text before and after, `entry/manager.log_action`), a
document's from its revisions, a board's from the cards, shapes and sketches
put on it. "Everything I edited last week" names no thing and is the
activity recap's (`activity.py`), so it is never read here.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import activity

#: The question asks about edits, not about what a thing says.
_ASKED = re.compile(
    r"\b(?:how many times|how often|edit history|version history|history of|"
    r"(?:last|first) (?:edit|chang|modif|updat|touch)\w*|"
    r"what(?:'s| has| have)? (?:i )?changed? in|what did i change in|"
    r"when (?:did|was|were|have|has)\b.*\b(?:edit|chang|modif|updat|touch)\w*|"
    r"(?:every|each|all the|which|what) (?:dates?|days?|times?) (?:(?:did|have) )?i (?:edit|chang|modif|updat|touch)\w*)",
    re.I,
)
#: "... and what did I add": the sentences its edits brought in and took out, said after the count.
_WHAT_CHANGED = re.compile(r"\bwhat (?:did|have) i (?:add|remov|delet|chang|writ|wrote)\w*|\bwhat (?:was|were|got|has been) (?:added|removed|changed)", re.I)
_EDIT = re.compile(r"\b(?:edit|chang|modif|updat|touch|histor|version)\w*", re.I)
_KIND_HINT = (
    ("note", re.compile(r"\bnotes?\b", re.I)),
    ("board", re.compile(r"\b(?:white)?boards?\b", re.I)),
    ("map", re.compile(r"\bmind ?maps?\b|\bmaps?\b", re.I)),
    ("diagram", re.compile(r"\b(?:diagrams?|flowcharts?)\b", re.I)),
    ("document", re.compile(r"\b(?:documents?|docs?)\b", re.I)),
)
_ARTICLE = {"note": "the note", "board": "the board", "map": "the mind map", "diagram": "the diagram", "document": "the document"}
#: Days named one by one; past this many the rest are counted.
_DAYS_SHOWN = 6
_WORD = re.compile(r"[a-z0-9']+")


def _words(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def _things(session: Session) -> list[dict]:
    """Every titled thing a person names: notes, boards, mind maps, documents."""
    from tessellate.core.database import Document, Entry

    out: list[dict] = []
    for entry in session.scalars(
        select(Entry).where(Entry.is_deleted == False, Entry.is_private == False, Entry.map_topic == False, Entry.is_draft == False)  # noqa: E712
    ).all():
        kind = activity._entry_kind(entry)
        out.append({"kind": kind, "id": entry.id, "title": activity._title_of(entry.content), "made": entry.created_at, "row": entry})
    for doc in session.scalars(select(Document).where(Document.deleted_at.is_(None))).all():
        kind = "diagram" if (doc.file_type or "") == "mmd" else "document"
        out.append({"kind": kind, "id": doc.id, "title": (doc.title or "").strip(), "made": doc.created_at, "row": doc})
    return [t for t in out if t["title"] and t["title"] != "Untitled"]


def named(session: Session, text: str) -> dict | None:
    """The one thing the question names: its whole title, the longest first; else, with a kind word said, the
    thing of that kind whose title shares the most words with the question (one clear winner only)."""
    asked = " " + " ".join(_words(text)) + " "
    things = _things(session)
    whole = [t for t in things if f" {' '.join(_words(t['title']))} " in asked]
    hints = {kind for kind, pattern in _KIND_HINT if pattern.search(text)}
    if whole:
        whole.sort(key=lambda t: (-len(t["title"]), t["kind"] not in hints))
        return whole[0]
    #: "my November budget" names Budget November: every word of a title of two or more, in any order.
    said = set(_words(text))
    loose = [t for t in things if len(_words(t["title"])) > 1 and set(_words(t["title"])) <= said]
    if len(loose) == 1:
        return loose[0]
    return _hinted(things, hints, said)


def _hinted(things: list[dict], hints: set[str], said: set[str]) -> dict | None:
    """With a kind word said, the thing of that kind whose title shares the most words with the question."""
    if not hints:
        return None
    scored = sorted(
        ((len({w for w in _words(t["title"]) if len(w) > 2} & said), t) for t in things if t["kind"] in hints),
        key=lambda pair: -pair[0],
    )
    if not scored or scored[0][0] == 0 or (len(scored) > 1 and scored[1][0] == scored[0][0]):
        return None
    return scored[0][1]


def _aware(at: datetime | None) -> datetime | None:
    return at.replace(tzinfo=timezone.utc) if at is not None and at.tzinfo is None else at


def _note_edits(session: Session, thing: dict) -> list[tuple[datetime, str, str]]:
    from tessellate.core.database import AuditLog

    rows = session.scalars(
        select(AuditLog).where(AuditLog.entity_type == "entry", AuditLog.entity_id == thing["id"], AuditLog.action == "edited").order_by(AuditLog.id)
    ).all()
    pairs = [(row, (row.payload or {}).get("before") or {}, (row.payload or {}).get("after") or {}) for row in rows]
    return [(_aware(row.created_at), b["content"], a["content"]) for row, b, a in pairs
            if isinstance(b.get("content"), str) and isinstance(a.get("content"), str) and b["content"] != a["content"]]


def _board_edits(session: Session, thing: dict) -> list[tuple[datetime, str, str]]:
    from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch

    stamps = [
        at
        for model in (WhiteboardNode, WhiteboardObject, WhiteboardSketch)
        for at in session.scalars(select(model.created_at).where(model.board_id == thing["id"])).all()
    ]
    return [(_aware(at), "", "") for at in sorted(a for a in stamps if a is not None)]


def _document_edits(session: Session, thing: dict) -> list[tuple[datetime, str, str]]:
    from tessellate.core.database import DocumentRevision

    revisions = session.scalars(select(DocumentRevision).where(DocumentRevision.document_id == thing["id"]).order_by(DocumentRevision.id)).all()
    out = [(_aware(r.created_at), "", "") for r in revisions if r.created_at is not None]
    doc = thing["row"]
    if not out and doc.updated_at and doc.created_at and doc.updated_at - doc.created_at > timedelta(minutes=1):
        out = [(_aware(doc.updated_at), "", "")]
    return out


def edits(session: Session, thing: dict) -> list[tuple[datetime, str, str]]:
    """(when, before, after) for each edit, oldest first. A board's edits carry no text."""
    if thing["kind"] == "note":
        return _note_edits(session, thing)
    if thing["kind"] in ("board", "map"):
        return _board_edits(session, thing)
    return _document_edits(session, thing)


def _times(n: int) -> str:
    return {1: "once", 2: "twice"}.get(n, f"{activity._n(n)} times")


def _days(days: list[date], today: date) -> str:
    said = [activity._say_day(d, today) for d in days[-_DAYS_SHOWN:]]
    if len(days) > _DAYS_SHOWN:
        said.insert(0, f"{activity._n(len(days) - _DAYS_SHOWN)} earlier days")
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


def _sentences(text: str) -> list[str]:
    out = []
    for part in _SENTENCE.split(text or ""):
        part = part.strip().lstrip("#").strip()
        if part and part not in out:
            out.append(part)
    return out


def _since_said(thing: dict, said: str, found: list, start: date, today: date) -> str:
    """What the text gained and lost since `start`: the text before the first edit after it, against today's."""
    later = [e for e in found if e[0].date() >= start]
    when = activity._say_day(start, today)
    if not later:
        return f"You have not edited {said} since {when}."
    if thing["kind"] != "note":
        return f"Since {when}, you have changed {said} {_times(len(later))}: on {_days(sorted({e[0].date() for e in later}), today)}."
    lines = [f"Since {when}, you have edited {said} {_times(len(later))}.", *_gained_lost(later)]
    return "\n".join(lines)


def _gained_lost(found: list) -> list[str]:
    """The sentences the edits in `found` brought in and took out, as bullet lines."""
    then, now = _sentences(found[0][1]), _sentences(found[-1][2])
    gained, lost = [s for s in now if s not in then], [s for s in then if s not in now]
    lines: list[str] = []
    if gained:
        lines += ["It gained these sentences:", *(f"- {s}" for s in gained)]
    if lost:
        lines += ["It lost these:", *(f"- {s}" for s in lost)]
    if not gained and not lost:
        lines.append("Its sentences read the same as before; the edits changed its layout or wording within them.")
    return lines


def asks(text: str) -> bool:
    """The words ask for an edit history ("how many times and when did I edit X", "... and what did I add"): one
    ask the history reader answers whole, never parts (`composer_long.asked_parts`)."""
    return len(text) <= 160 and bool(_ASKED.search(text)) and bool(_EDIT.search(text))


def _asked_thing(session: Session, text: str, today: date) -> tuple[dict, tuple | None] | None:
    """(the thing named, the time window or None) of an edit-history question, or None when it is not one."""
    if not asks(text):
        return None
    window = activity._window(text, today)
    thing = named(session, text.replace(window[0], " ") if window else text)
    return (thing, window) if thing is not None else None


def answer(session: Session, typed: str, now: datetime) -> str | None:
    """The edit history of the thing the question names, or None."""
    text = " ".join(str(typed or "").replace("?", " ").split())
    today = now.date()
    if (asked := _asked_thing(session, text, today)) is None:
        return None
    thing, window = asked
    said = f"{_ARTICLE[thing['kind']]} {_link(thing)}"
    found = edits(session, thing)
    if window and re.search(r"\bsince\b", text, re.I):
        return _since_said(thing, said, found, window[1][0], today)
    made = activity._say_day(_aware(thing["made"]).date(), today) if thing["made"] else ""
    since_made = f" since you made it on {made}" if made else ""
    verb = "changed" if thing["kind"] in ("board", "map") else "edited"
    if not found:
        return f"You have never {verb} {said}{since_made}."
    if re.search(r"\blast\b", text, re.I) and not re.search(r"\bhow (?:many|often)\b", text, re.I):
        return _last_said(verb, said, found, since_made, today)
    days = sorted({e[0].date() for e in found})
    on = f": on {_days(days, today)}" if len(days) == len(found) else f", over {activity._n(len(days))} days ({_days(days, today)})"
    line = f"You have {verb} {said} {_times(len(found))}{since_made}{on}."
    if thing["kind"] == "note" and _WHAT_CHANGED.search(text):
        return "\n".join([line, *_gained_lost(found)])
    return line


def _last_said(verb: str, said: str, found: list, since_made: str, today: date) -> str:
    rest = f" It is the only edit{since_made}." if len(found) == 1 else f" You have {verb} it {_times(len(found))}{since_made}."
    return f"You last {verb} {said} on {activity._say_day(found[-1][0].date(), today)}.{rest}"


def _link(thing: dict) -> str:
    kind = "document" if thing["kind"] == "diagram" else thing["kind"]
    return activity._link(kind, thing["id"], thing["title"])
