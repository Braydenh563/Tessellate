"""`/review`: the spaced-repetition queue over notes (L-chat-828).

A card is a question `ai/study.cards` reads out of a note with no model; only its schedule is stored
(`ReviewCard`, `core/spaced.py` says when it is next due), and the words are read from the note again each time,
so a private, binned or rewritten note never leaves them behind. Everything stays on this computer.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import study
from tessellate.core import spaced
from tessellate.core.database import utcnow
from tessellate.core.deps import get_session
from tessellate.repo import review, visible_notes

router = APIRouter(prefix="/review", tags=["review"])

#: A category adds at most this many notes at once, and a note at most this many cards (a long note is not one sitting).
MAX_NOTES = 200
MAX_CARDS_PER_NOTE = 30


class Enrol(BaseModel):
    note_ids: list[int] = Field(default_factory=list, max_length=MAX_NOTES)
    category_id: int | None = None


class Grade(BaseModel):
    grade: str = Field(pattern="^(again|hard|good|easy)$")


class Schedule(BaseModel):
    """A card's schedule as `grade` returned it in `before`, to put it back (Undo)."""

    interval_days: int = Field(ge=0, le=36500)
    ease: float = Field(ge=1.3, le=3.0)
    reps: int = Field(ge=0, le=10000)
    lapses: int = Field(ge=0, le=10000)
    due: datetime
    last_at: datetime | None = None


class Drop(BaseModel):
    card_ids: list[int] = Field(max_length=MAX_NOTES * MAX_CARDS_PER_NOTE)


def _enrol_note(session: Session, note_id: int, now, made: list[int]) -> int:
    content = visible_notes.content_of(session, note_id)
    if not content:
        return 0
    have = review.known_keys(session, note_id)
    added = 0
    for card in study.cards(content)[:MAX_CARDS_PER_NOTE]:
        key = study.card_key(card)
        if key not in have:
            made.append(review.add(session, note_id, key, now).id)
            have.add(key)
            added += 1
    return added


def _schedule_of(row) -> dict:
    return {"interval_days": row.interval_days, "ease": row.ease, "reps": row.reps, "lapses": row.lapses,
            "due": row.due.isoformat(), "last_at": row.last_at.isoformat() if row.last_at else None}


@router.get("/summary")
def summary(session: Session = Depends(get_session)) -> dict:
    due, total = review.counts(session, utcnow())
    return {"due": due, "total": total}


@router.get("/queue")
def queue(limit: int = 20, session: Session = Depends(get_session)) -> dict:
    """The due cards with their words, read from the notes now; a card whose question left its note is dropped."""
    now = utcnow()
    cards: list[dict] = []
    for row in review.due(session, now, max(1, min(limit, 50))):
        content = visible_notes.content_of(session, row.entry_id) or ""
        found = next((c for c in study.cards(content) if study.card_key(c) == row.key), None)
        if found is None:
            review.drop(session, row)
            continue
        cards.append({"id": row.id, "note_id": row.entry_id, "title": study.title_of(content), "q": found.q, "a": found.a, "reps": row.reps})
    session.commit()
    return {"cards": cards, "due": review.counts(session, now)[0]}


@router.post("/notes")
def enrol(body: Enrol, session: Session = Depends(get_session)) -> dict:
    """Put notes' cards in the queue, due now. By ids, or every note of a category."""
    ids = list(dict.fromkeys(body.note_ids))
    if body.category_id is not None:
        ids += [i for i in review.category_note_ids(session, body.category_id, MAX_NOTES) if i not in ids]
    now = utcnow()
    made: list[int] = []
    added = sum(_enrol_note(session, i, now, made) for i in ids[:MAX_NOTES])
    session.commit()
    return {"added": added, "notes": len(ids), "card_ids": made}


@router.post("/drop")
def drop(body: Drop, session: Session = Depends(get_session)) -> dict:
    """Take cards out by id (Undo of an enrol)."""
    gone = review.drop_ids(session, body.card_ids)
    session.commit()
    return {"removed": gone}


@router.delete("/notes/{note_id}")
def leave(note_id: int, session: Session = Depends(get_session)) -> dict:
    gone = review.drop_note(session, note_id)
    session.commit()
    return {"removed": gone}


@router.post("/{card_id}/grade")
def grade(card_id: int, body: Grade, session: Session = Depends(get_session)) -> dict:
    row = review.get(session, card_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That card is not in the queue.")
    now = utcnow()
    before = _schedule_of(row)
    nxt = spaced.schedule(row.interval_days, row.ease, row.reps, body.grade, now)
    row.interval_days, row.ease, row.reps, row.due, row.last_at = nxt["interval_days"], nxt["ease"], nxt["reps"], nxt["due"], now
    if nxt["lapsed"]:
        row.lapses += 1
    session.commit()
    return {"due": nxt["due"].isoformat(), "interval_days": nxt["interval_days"], "before": before}


@router.post("/{card_id}/restore")
def restore(card_id: int, body: Schedule, session: Session = Depends(get_session)) -> dict:
    """Put a card's schedule back as it was before a grade (Undo)."""
    row = review.get(session, card_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That card is not in the queue.")
    row.interval_days, row.ease, row.reps, row.lapses, row.due, row.last_at = (
        body.interval_days, body.ease, body.reps, body.lapses, body.due, body.last_at)
    session.commit()
    return {"due": row.due.isoformat()}
