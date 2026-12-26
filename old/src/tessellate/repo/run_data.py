"""The rows a code run may be given (`api/routes_run_data.py`): never a
private one, nor one in a private space, whether the vault is open or not."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Document, Entry, Space
from tessellate.core.filetypes import normalise


def _open_note(query):  # noqa: ANN001, ANN202
    private_spaces = select(Space.id).where(Space.is_private.is_(True))
    return query.where(
        Entry.is_deleted.is_(False),
        Entry.is_private.is_(False),
        Entry.is_draft.is_(False),
        Entry.archived_at.is_(None),
        Entry.is_board.is_(False),
        Entry.workspace_id.notin_(private_spaces),
    )


def open_note_tags(session: Session) -> list[tuple[int, str]]:
    """Every open note's id and its stored tags."""
    return [(row[0], row[1]) for row in session.execute(_open_note(select(Entry.id, Entry.tags)))]


def open_notes(session: Session, ids: Iterable[int]) -> list[Entry]:
    wanted = set(ids)
    rows = session.scalars(_open_note(select(Entry)).where(Entry.id.in_(wanted)))
    return sorted(rows, key=lambda e: (e.created_at, e.id))


def open_csv(session: Session) -> list[Document]:
    """The CSV documents, newest edit first."""
    private_spaces = select(Space.id).where(Space.is_private.is_(True))
    return list(session.scalars(
        select(Document)
        .where(
            Document.deleted_at.is_(None),
            Document.archived_at.is_(None),
            Document.is_private.is_(False),
            Document.file_type == normalise("csv"),
            Document.workspace_id.notin_(private_spaces),
        )
        .order_by(Document.updated_at.desc(), Document.id.desc())
    ))
