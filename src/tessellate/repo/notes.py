"""Plain reads of note rows that several routes share (L-world-class-820).

Each answers rows the caller then filters or shapes; the floors a caller must
add (private, draft, board) stay with it. See `repo/__init__.py` for the rules
every repository keeps.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Entry, EntryRevision
from tessellate.entry import private_board
from tessellate.entry.manager import note_is_sealed, tags_from_json


def find(session: Session, entry_id: int) -> Entry | None:
    """One note by id, binned and private ones included, or None."""
    return session.get(Entry, entry_id)


def revision(session: Session, revision_id: int) -> EntryRevision | None:
    """One saved per-edit snapshot by id, or None."""
    return session.get(EntryRevision, revision_id)


def latest_revision_id(session: Session, entry_id: int) -> int | None:
    return session.scalar(select(func.max(EntryRevision.id)).where(EntryRevision.entry_id == entry_id))


def by_ids(session: Session, ids: Iterable[int]) -> list[Entry]:
    """The notes with these ids, binned and private ones included."""
    return list(session.scalars(select(Entry).where(Entry.id.in_(list(ids)))).all())


def archived_among(session: Session, ids: Iterable[int]) -> set[int]:
    return set(session.scalars(select(Entry.id).where(Entry.id.in_(list(ids)), Entry.archived_at.is_not(None))))


def live_by_ids(session: Session, ids: Iterable[int]) -> list[Entry]:
    """The notes with these ids that are not binned."""
    return list(session.scalars(select(Entry).where(Entry.id.in_(list(ids)), Entry.is_deleted.is_(False))).all())


def child_ids(session: Session, parent_id: int) -> list[int]:
    return list(session.scalars(select(Entry.id).where(Entry.parent_id == parent_id, Entry.is_deleted == False)))  # noqa: E712


def board_count(session: Session) -> int:
    """Live entries that carry board settings (maps and boards)."""
    return (
        session.scalar(select(func.count(Entry.id)).where(Entry.is_deleted == False, private_board.SETTINGS_COLUMN.is_not(None)))  # noqa: E712
        or 0
    )


def by_source_url(session: Session, url: str) -> Entry | None:
    return session.scalar(
        select(Entry).where(Entry.source_url == url, Entry.is_deleted.is_(False)).order_by(Entry.id).limit(1)
    )


def source_texts(session: Session) -> list[tuple[str, str | None, bool]]:
    """(source path, content, is private) of every live note that came from a file."""
    return [
        (path, content, private)
        for path, content, private in session.execute(
            select(Entry.source_path, Entry.content, Entry.is_private).where(
                Entry.source_path != "", Entry.is_deleted.is_(False)
            )
        )
    ]


def mentioning(
    session: Session,
    likes: list[str],
    limit: int,
    *,
    linked_ids: set[int] | None = None,
    except_id: int | None = None,
) -> list[Entry]:
    """Live, non-private notes whose text matches any LIKE (or whose id is in `linked_ids`), newest first.

    A private note is encrypted at rest, so its content would not match the
    LIKE anyway; the filter keeps that true by decision rather than by side effect.
    """
    matches = [Entry.content.ilike(like, escape=LIKE_ESCAPE) for like in likes]
    if linked_ids is not None:
        matches.insert(0, Entry.id.in_(linked_ids))
    where = [Entry.is_deleted.is_(False), Entry.is_private.is_(False), or_(*matches)]
    if except_id is not None:
        where.insert(0, Entry.id != except_id)
    return list(session.scalars(select(Entry).where(*where).order_by(Entry.id.desc()).limit(limit)))


def created_span(session: Session, filters) -> tuple:  # noqa: ANN001
    """(the oldest, the newest) `created_at` among the notes the filters keep; None for an empty notebook."""
    return session.query(func.min(Entry.created_at), func.max(Entry.created_at)).filter(*filters).one()


def newest_boards(session: Session, limit: int) -> list[Entry]:
    """The newest live, non-private boards."""
    return list(
        session.scalars(
            select(Entry)
            .where(Entry.is_board.is_(True), Entry.is_deleted.is_(False), Entry.is_private.is_(False))
            .order_by(Entry.created_at.desc())
            .limit(limit)
        )
    )


def pinned_context(session: Session, limit: int) -> list[Entry]:
    """The live, non-private notes pinned as AI context, oldest id first, `limit` at most."""
    return list(
        session.scalars(
            select(Entry)
            .where(Entry.pinned_context.is_(True), Entry.is_deleted.is_(False), Entry.is_private.is_(False))
            .order_by(Entry.id)
            .limit(limit)
        )
    )


def pinned_count(session: Session) -> int:
    """Live notes pinned as AI context, private ones included."""
    return len(session.scalars(select(Entry.id).where(Entry.pinned_context.is_(True), Entry.is_deleted.is_(False))).all())


def any_live(session: Session) -> bool:
    """Whether the notebook holds a live note at all."""
    return session.scalar(select(Entry.id).where(Entry.is_deleted == False).limit(1)) is not None  # noqa: E712


def with_task_boxes(session: Session, limit: int) -> list[Entry]:
    """Live, non-private, non-board, unarchived notes with a `[ ]` box, newest edit first; `limit` at most."""
    return list(
        session.scalars(
            select(Entry)
            .where(
                Entry.is_deleted == False,  # noqa: E712
                Entry.is_private == False,  # noqa: E712
                Entry.is_board == False,  # noqa: E712
                Entry.archived_at.is_(None),
                Entry.content.like("%[%]%"),
            )
            .order_by(Entry.updated_at.desc(), Entry.id.desc())
            .limit(limit)
        )
    )


def stands(session: Session, ids: list[int]) -> list[dict]:
    """Where each of these notes stands now, whatever space is open: a card in Ask stays on screen after its space is
    left. A locked private one, or one in a locked space, is left out: nothing is said of it (`reminders.states`)."""
    held = {key: session.info.pop(key) for key in ("workspace_id", "hidden_workspaces") if key in session.info}
    try:
        rows = {row.id: row for row in session.scalars(select(Entry).where(Entry.id.in_(ids)))}
    finally:
        session.info.update(held)
    kept = set(session.execute(text("SELECT id FROM entries")).scalars()) if len(rows) < len(ids) else set()
    return [
        {"id": row.id, "gone": bool(row.is_deleted), "pinned": bool(row.pinned), "archived": row.archived_at is not None, "tags": tags_from_json(row.tags)}
        for row in rows.values() if not note_is_sealed(row.is_private)
    ] + [{"id": i, "gone": True, "pinned": False, "archived": False, "tags": []} for i in ids if i not in rows and i not in kept]


def contents_newer_than(session: Session, entry_id: int, where: tuple, limit: int) -> list[str]:
    """The words of the notes written after `entry_id`, newest first, under the reader's `where`."""
    written = select(Entry.created_at).where(Entry.id == entry_id).scalar_subquery()
    return [c or "" for c in session.scalars(select(Entry.content).where(Entry.created_at > written, *where).order_by(Entry.created_at.desc()).limit(limit))]
