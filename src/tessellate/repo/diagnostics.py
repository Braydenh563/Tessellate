"""Counts the diagnostics report reads (L-world-class-820).

See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

import sqlite3

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core import filecheck
from tessellate.core.database import Attachment, Entry, MediaUpload


def entry_counts(session: Session) -> dict[str, int]:
    """Every entry row, the binned ones and the private ones."""
    count = select(func.count(Entry.id))
    return {
        "entries": session.scalar(count) or 0,
        "entries_deleted": session.scalar(count.where(Entry.is_deleted == True)) or 0,  # noqa: E712
        "entries_private": session.scalar(count.where(Entry.is_private == True)) or 0,  # noqa: E712
    }


def kind_counts(session: Session) -> dict[str, int]:
    """Every live row, then the three kinds a person counts separately (notes, drafts, boards).

    Settings, About said "96 notes" for a notebook whose dashboard said 44: the
    other 52 were boards and drafts. The same split the dashboard uses.
    """
    count = func.count(Entry.id)
    board, draft = Entry.is_board == True, Entry.is_draft == True  # noqa: E712
    kinds = {
        "entries": count,
        "notes": count.filter(Entry.is_board == False, Entry.is_draft == False),  # noqa: E712
        "drafts": count.filter(Entry.is_board == False, draft),  # noqa: E712
        "boards": count.filter(board),
    }
    #: One read of the table, not one a kind.
    row = session.execute(select(*(made.label(name) for name, made in kinds.items())).where(Entry.is_deleted == False)).one()  # noqa: E712
    return {name: int(n) for name, n in row._mapping.items()}


def file_counts(session: Session) -> dict[str, int]:
    return {
        "media": session.scalar(select(func.count(MediaUpload.id))) or 0,
        "attachments": session.scalar(select(func.count(Attachment.id))) or 0,
    }


def note_count(session: Session) -> int:
    return (
        session.scalar(
            select(func.count(Entry.id)).where(
                Entry.is_deleted == False, Entry.is_board == False, Entry.is_draft == False  # noqa: E712
            )
        )
        or 0
    )


def integrity_faults(session: Session) -> tuple[list[str], list[str]]:
    """The whole check as (damage to the notebook, faults of a search index), also for a file the check cannot read."""
    try:
        return filecheck.check(session.connection().connection.driver_connection, full=True)
    except sqlite3.DatabaseError:
        return ["the file could not be read"], []
