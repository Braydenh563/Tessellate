"""The bin for what a person keeps: bookmarks, goals and contacts (L-general-3330).

`entry/bin.py` holds the bin of documents and reminders and the switch every reader uses (`including_binned`); the
repositories here sit above it, so what needs their `purge` sits above them."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import literal, select, union_all
from sqlalchemy.orm import Session

from tessellate.core import events
from tessellate.core.database import BinnedReading, Bookmark, Contact, Goal, Recording, utcnow
from tessellate.entry.bin import including_binned
from tessellate.repo import NotFound, bookmarks, contacts, content, goals

_KINDS = {"bookmark": (Bookmark, bookmarks), "goal": (Goal, goals), "contact": (Contact, contacts)}


def kinds_held(session: Session) -> set[str]:
    """Which kinds have something in the bin, in one statement: the Library asks on every visit, and most bins hold
    one kind or none (tests/test_perf_2000.py counts the statements)."""
    models = {**{kind: model for kind, (model, _) in _KINDS.items()}, "recording": Recording, "reading": BinnedReading}
    with including_binned(session):
        asked = (select(literal(kind)).where(select(m.id).where(m.deleted_at.is_not(None)).exists()) for kind, m in models.items())
        return set(session.scalars(union_all(*asked)))


def binned(session: Session, kind: str) -> list:
    """The ones of this kind in the bin, newest first."""
    model, _ = _KINDS[kind]
    with including_binned(session):
        return list(session.scalars(select(model).where(model.deleted_at.is_not(None)).order_by(model.deleted_at.desc())))


def purge_by_id(session: Session, kind: str, row_id: int) -> dict:
    """What each kind's purge route answers with. Its repository refuses one that is not in the bin."""
    adapter = content.KINDS[kind]
    row = adapter.find_any(session, row_id)
    if row is None:
        raise NotFound(f"That {adapter.noun} could not be found.")
    with including_binned(session):
        _KINDS[kind][1].purge(session, row)
    session.commit()
    return {"purged": row_id}


def empty(session: Session, before: datetime | None = None) -> int:
    """Everything of these kinds in the bin for good, or what was binned before then. Commits."""
    rows = [(kind, row) for kind in _KINDS for row in binned(session, kind) if before is None or row.deleted_at < before]
    with including_binned(session):
        for kind, row in rows:
            _KINDS[kind][1].purge(session, row)
        if rows:
            events.record(session, "purged", "recycle_bin", None, f"{len(rows)} bookmarks, goals and contacts")
        session.commit()
    return len(rows)


def purge_expired(session: Session, days: int) -> int:
    """The rule the bin's notes follow (`manager_purge.purge_expired_deleted`)."""
    return empty(session, utcnow() - timedelta(days=days))
