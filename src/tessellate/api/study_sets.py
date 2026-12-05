"""Quizzes and flashcard decks kept in the Library (L-chat-285, CHAT_PLAN decision 82).

A quiz started in Chat, or a deck made there, is a markdown document marked
in its `properties` column (`{"study": {"kind", "retake", ...}}`), so the
bin, history, search and export come with it. One document per kind and
name: a retake rewrites it and keeps the last score. The composer says what
to keep (`composer_study.Reply.study`); this module writes and commits it, as
the chat turn's other writes do.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database_base import stamp
from tessellate.core.database_models_more import Document

KINDS = {"quiz": "Quiz", "deck": "Flashcards"}


def marked(doc: Document) -> dict | None:
    """The study record a document carries, or None for a plain document."""
    try:
        found = json.loads(doc.properties or "{}").get("study")
    except (ValueError, TypeError, AttributeError):
        return None
    return found if isinstance(found, dict) and found.get("kind") in KINDS else None


def _text(kind: str, name: str, cards: list) -> str:
    out = [f"# {KINDS[kind]}: {name}", ""]
    for q, a in cards:
        out += [f"**Q:** {q}", f"**A:** {a}", ""]
    return "\n".join(out).rstrip() + "\n"


def _find(session: Session, title: str, kind: str) -> Document | None:
    rows = session.scalars(select(Document).where(Document.deleted_at.is_(None), Document.properties.like("%study%")))
    return next((d for d in rows if d.title == title and (marked(d) or {}).get("kind") == kind), None)


def _save(session: Session, record: dict) -> None:
    kind, name = record["kind"], record["name"]
    title = f"{KINDS[kind]}: {name}"[:200]
    doc = _find(session, title, kind)
    if record.get("cards"):
        if doc is None:
            doc = Document(title=title, file_type="md")
            session.add(doc)
        doc.content = _text(kind, name, record["cards"])
        kept = {**(marked(doc) or {}), "kind": kind, "retake": record.get("retake", ""), "cards": len(record["cards"])}
    elif doc is not None and record.get("answered"):
        kept = {**(marked(doc) or {}), "score": record["score"], "answered": record["answered"]}
    else:
        return
    doc.properties = json.dumps({**json.loads(doc.properties or "{}"), "study": kept})
    doc.updated_at = stamp()
    session.flush()


def keep(session: Session, events: list[dict]) -> list[dict]:
    """The turn's events less its `study` records, each written to the Library."""
    out = [e for e in events if e.get("type") != "study"]
    if len(out) < len(events):
        for event in events:
            if event.get("type") == "study":
                _save(session, event["study"])
        session.commit()
    return out


def questions(content: str) -> str:
    """The questions a quiz or deck holds, one per line, for its card."""
    return "\n".join(line[6:].strip() for line in (content or "").splitlines() if line.startswith("**Q:**"))


def count(session: Session) -> int:
    """How many documents are quizzes or decks, counted apart from documents
    as `routes_library._totals` counts its documents."""
    rows = session.scalars(select(Document).where(Document.properties.like("%study%")))
    return sum(1 for d in rows if marked(d))


def detail(record: dict) -> str:
    """The Library card's line: a quiz's last score, else how many cards."""
    if record.get("answered"):
        return f"Last score {record['score']} of {record['answered']}"
    cards = int(record.get("cards") or 0)
    return f"{cards} card{'' if cards == 1 else 's'}" if record["kind"] == "deck" else f"{cards} question{'' if cards == 1 else 's'}, not taken yet"
