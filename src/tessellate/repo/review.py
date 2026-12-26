"""The spaced-repetition schedule's rows (L-chat-828). Reads and flushes; the route commits (see `repo/__init__.py`)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, ReviewCard


def known_keys(session: Session, entry_id: int) -> set[str]:
    return set(session.scalars(select(ReviewCard.key).where(ReviewCard.entry_id == entry_id)))


def add(session: Session, entry_id: int, key: str, now: datetime) -> ReviewCard:
    card = ReviewCard(entry_id=entry_id, key=key, due=now, created_at=now)
    session.add(card)
    session.flush()
    return card


def _seen():  # noqa: ANN202
    """A card of a note still visible: not binned, not private."""
    return and_(Entry.is_deleted.is_(False), Entry.is_private.is_(False))


def days(session: Session) -> list[tuple[int, int, datetime]]:
    """Every card as (its id, its note, when it is due), the soonest first: what the Statistics page counts."""
    query = select(ReviewCard.id, ReviewCard.entry_id, ReviewCard.due).join(Entry, Entry.id == ReviewCard.entry_id).where(_seen())
    return [tuple(row) for row in session.execute(query.order_by(ReviewCard.due, ReviewCard.id))]


def due(session: Session, now: datetime, limit: int) -> list[ReviewCard]:
    """Due cards of notes still visible, most overdue first."""
    query = (
        select(ReviewCard)
        .join(Entry, Entry.id == ReviewCard.entry_id)
        .where(ReviewCard.due <= now, _seen())
        .order_by(ReviewCard.due, ReviewCard.id)
        .limit(limit)
    )
    return list(session.scalars(query))


def counts(session: Session, now: datetime) -> tuple[int, int]:
    """`(due now, all)` over notes still visible."""
    base = select(func.count(ReviewCard.id)).join(Entry, Entry.id == ReviewCard.entry_id).where(_seen())
    return session.scalar(base.where(ReviewCard.due <= now)) or 0, session.scalar(base) or 0


def get(session: Session, card_id: int) -> ReviewCard | None:
    return session.get(ReviewCard, card_id)


def drop(session: Session, card: ReviewCard) -> None:
    session.delete(card)
    session.flush()


def drop_note(session: Session, entry_id: int) -> int:
    rows = list(session.scalars(select(ReviewCard).where(ReviewCard.entry_id == entry_id)))
    for row in rows:
        session.delete(row)
    session.flush()
    return len(rows)


def category_note_ids(session: Session, category_id: int, limit: int) -> list[int]:
    return list(
        session.scalars(
            select(Entry.id).where(Entry.category_id == category_id, Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == False).limit(limit)  # noqa: E712
        )
    )


def drop_ids(session: Session, ids: list[int]) -> int:
    rows = list(session.scalars(select(ReviewCard).where(ReviewCard.id.in_(ids)))) if ids else []
    for row in rows:
        session.delete(row)
    session.flush()
    return len(rows)
