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
from datetime import date

from sqlalchemy.orm import Session

from tessellate.api import study_review
from tessellate.core import clock
from tessellate.core.database_base import stamp
from tessellate.core.database_models_more import Document
from tessellate.repo import study as repo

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
    rows = repo.marked_rows(session)
    return next((d for d in rows if d.title == title and (marked(d) or {}).get("kind") == kind), None)


def _save(session: Session, record: dict) -> Document | None:
    """Write the record; the document when it was made new by this call (L-chat-501), else None."""
    kind, name = record["kind"], record["name"]
    title = f"{KINDS[kind]}: {name}"[:200]
    doc = _find(session, title, kind)
    made = None
    if record.get("cards"):
        if doc is None:
            doc = made = repo.add(session, title)
        doc.content = _text(kind, name, record["cards"])
        kept = {**(marked(doc) or {}), "kind": kind, "retake": record.get("retake", ""), "cards": len(record["cards"]),
                **({"score": record["score"], "answered": record["answered"]} if record.get("answered") else {})}
    elif doc is not None and record.get("answered"):
        kept = {**(marked(doc) or {}), "score": record["score"], "answered": record["answered"]}
    elif doc is not None and record.get("reviewed"):
        kept = dict(marked(doc) or {})
    else:
        return None
    if record.get("answered") or record.get("reviewed"):
        #: A scored run or a deck run to the end moves the set's review on (L-chat-828).
        kept["review"] = study_review.scheduled(kept.get("review"), study_review.passed(record), clock.today())
    doc.properties = json.dumps({**json.loads(doc.properties or "{}"), "study": kept})
    doc.updated_at = stamp()
    session.flush()
    return made


def keep(session: Session, events: list[dict]) -> list[dict]:
    """The turn's events less its `study` records, each written to the Library."""
    out = [e for e in events if e.get("type") != "study"]
    if len(out) < len(events):
        made = [d for event in events if event.get("type") == "study" and (d := _save(session, event["study"])) is not None]
        session.commit()
        for doc in made:
            out = _said_made(out, doc)
    return out


def _said_made(events: list[dict], doc: Document) -> list[dict]:
    """A set made by asking is said, with how to take it back: no write goes unannounced (L-chat-501)."""
    from tessellate.ai import consent_store

    consent_store.note_latest(f"Saved {doc.title} to the Library", [{"name": "delete_document", "arguments": {"document_id": doc.id}}])
    note = {"type": "answer", "delta": f"\n\nSaved to your Library as “{doc.title}”. Say “undo that” to bin it."}
    #: Before the offer's own label, which the answer can end on.
    labels = {str((e.get("offer") or {}).get("label") or "") for e in events if e.get("type") == "offer"} - {""}
    last = max((i for i, e in enumerate(events) if e.get("type") == "answer"), default=-1)
    if last < 0:
        return [*events, note]
    tail = str(events[last].get("delta") or "")
    label = next((x for x in labels if tail.rstrip().endswith(x)), "")
    if not label:
        return [*events[: last + 1], note, *events[last + 1:]]
    cut = tail.rstrip().removesuffix(label).rstrip()
    return [*events[:last], {**events[last], "delta": f"{cut}{note['delta']}\n\n{label}"}, *events[last + 1:]]


def questions(content: str) -> str:
    """The questions a quiz or deck holds, one per line, for its card."""
    return "\n".join(line[6:].strip() for line in (content or "").splitlines() if line.startswith("**Q:**"))


def count(session: Session) -> int:
    """How many documents are quizzes or decks, counted apart from documents
    as `routes_library._totals` counts its documents."""
    rows = repo.marked_rows(session, live_only=False)
    return sum(1 for d in rows if marked(d))


def detail(record: dict) -> str:
    """The Library card's line: a quiz's last score, else how many cards; then when it is next due for review."""
    if record.get("answered"):
        said = f"Last score {record['score']} of {record['answered']}"
    else:
        cards = int(record.get("cards") or 0)
        said = f"{cards} card{'' if cards == 1 else 's'}" if record["kind"] == "deck" else f"{cards} question{'' if cards == 1 else 's'}, not taken yet"
    due = str((record.get("review") or {}).get("due") or "")
    if not due:
        return said
    day, today = study_review.due_day(record, None), clock.today()
    return f"{said}, due for review" if day and day <= today else f"{said}, review on {day.day} {day:%b}" if day else said


def due(session: Session, today: date) -> list[tuple[date, str, str, str]]:
    """(due day, kind, name, the line that starts it) for each saved set due by `today`, oldest due first."""
    out = []
    for doc in repo.marked_rows(session):
        record = marked(doc)
        day = study_review.due_day(record, doc.created_at) if record else None
        if record and day and day <= today:
            name = doc.title.split(": ", 1)[-1]
            start = str(record.get("retake") or "").strip() or (f"Study flashcards from {name}" if record["kind"] == "deck" else f"Quiz me on {name}")
            out.append((day, record["kind"], name, start))
    return sorted(out, key=lambda row: (row[0], row[2].casefold()))


def review_events(session: Session, today: date) -> list[dict]:
    """The queue as the turn's answer, each due set's start line as a chip."""
    rows = due(session, today)
    if not rows:
        upcoming = _next_due(session, today)
        after = f" The next is due on {upcoming[0].day} {upcoming[0]:%B}: {upcoming[1]}." if upcoming else " Save a quiz or a deck from Chat and it joins the queue."
        return [{"type": "answer", "delta": f"Nothing is due for review today.{after}"}]
    kinds = {"quiz": "quiz", "deck": "flashcards"}
    lines = [f"- **{name}** ({kinds[kind]}), due {study_review.said_when(day, today)}" for day, kind, name, _ in rows[:8]]
    head = f"{len(rows)} saved set{'' if len(rows) == 1 else 's'} due for review:"
    return [{"type": "answer", "delta": "\n".join([head, "", *lines])},
            {"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [start for *_, start in rows[:4]]}}]


def _next_due(session: Session, today: date) -> tuple[date, str] | None:
    ahead = [(day, doc.title.split(": ", 1)[-1]) for doc in repo.marked_rows(session)
             if (record := marked(doc)) and (day := study_review.due_day(record, doc.created_at)) and day > today]
    return min(ahead) if ahead else None
