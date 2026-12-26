"""The activity log's reads and its one slice delete (L-world-class-820).

`api/routes_settings.py` shapes these rows into the viewer, the CSV and the
feed. See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.core.database import Bookmark, Document, Entry, Goal, Reminder
from tessellate.core.database_contacts import Contact
from tessellate.core.database_models_more import AuditLog, Recording
from tessellate.entry.contact_people import shown_contacts
from tessellate.entry.manager_text import display_title


def events_page(session: Session, row_id: int | None, entity_type: str, limit: int) -> list[AuditLog]:
    query = select(AuditLog)
    if row_id is not None:
        query = query.where(AuditLog.id == row_id)
    elif entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    return list(session.scalars(query.order_by(AuditLog.id.desc()).limit(limit)))


def delete_corrections(session: Session, ids: list[int]) -> None:
    """Delete these `correction` events (and no other action sharing an id)."""
    for row in session.scalars(select(AuditLog).where(AuditLog.id.in_(ids), AuditLog.action == "correction")):
        session.delete(row)


def newest_correction_id(session: Session) -> int:
    """The id of the latest `correction` event, 0 when there is none."""
    return session.scalar(select(func.max(AuditLog.id)).where(AuditLog.action == "correction")) or 0


def newest_id(session: Session) -> int:
    """The newest event's id, 0 before the first."""
    return session.scalar(select(func.max(AuditLog.id))) or 0


def find(session: Session, event_id: int) -> AuditLog | None:
    """One audit row by id, or None."""
    return session.get(AuditLog, event_id)


def delete(session: Session, row: AuditLog) -> None:
    """Delete one audit row; the caller commits."""
    session.delete(row)


def delete_event(session: Session, event_id: int) -> bool:
    """Delete one audit row by id (a reopened tension's own correction); False when it is gone."""
    row = session.get(AuditLog, event_id)
    if row is None:
        return False
    session.delete(row)
    return True


def not_private(query):  # noqa: ANN001, ANN201
    """Drop every event about a private note, and the vault's own.

    The file leaves the app, and a private note exists so that nothing about
    what it says does. An event on one carries its title or a clip of it in
    `detail`; the vault's events (unlocking, re-keying) say that private notes
    exist and when they were opened. Neither is part of a hand-over file.

    Two ways an event is about a private note: the note is still there and
    private (looked up by id), or it was purged, and its id matches nothing
    any more. A purge seals the events it leaves behind with a `private` flag
    in their payload (`manager_purge.seal_private_events`), and that flag is the
    second test. `is_(True)` rather than `== True`, so an event with no
    payload at all (SQL null) is kept rather than dropped by a null compare.
    """
    private_ids = select(Entry.id).where(Entry.is_private == True)  # noqa: E712
    return query.where(
        AuditLog.entity_type != "vault",
        ~(AuditLog.entity_type.in_(("entry", "note", "entries")) & AuditLog.entity_id.in_(private_ids)),
        ~AuditLog.payload["private"].as_boolean().is_(True),
    )


def export_page(session: Session, entity_type: str, limit: int, offset: int) -> tuple[int, list[AuditLog]]:
    """(the filtered set's size, one page of it oldest first), private notes' events left out."""
    query = not_private(select(AuditLog))
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    return total, list(session.scalars(query.order_by(AuditLog.id).limit(limit).offset(offset)))


def feed(
    session: Session, since: int, types: list[str], quiet_actions: list[str] | None, tail: int, limit: int
) -> list[AuditLog]:
    """Events after `since`, oldest first; `tail` takes the newest that many instead.
    `quiet_actions` is the list to leave out, or None to keep them all."""
    query = select(AuditLog).where(AuditLog.id > since)
    if types:
        query = query.where(AuditLog.entity_type.in_(types))
    if quiet_actions is not None:
        query = query.where(AuditLog.action.notin_(quiet_actions))
    if tail:
        return list(session.scalars(query.order_by(AuditLog.id.desc()).limit(tail)))[::-1]
    return list(session.scalars(query.order_by(AuditLog.id.asc()).limit(limit)))


#: The kinds the feed names, which are the ones the Dashboard's Recent activity asks for beside notes.
FEED_KINDS = ("document", "board", "reminder", "goal", "bookmark", "contact", "recording")


def feed_names(session: Session, rows: list[AuditLog]) -> dict[tuple[str, int], str]:
    """What the things these events are about are called, keyed by kind and id, for every kind the Dashboard's feed
    lists (L-general-3325). A note's name is the notes list's own. A private one has no entry here: the feed never
    says it, nor one in the bin, which has nothing to open."""
    ids: dict[str, set[int]] = {kind: set() for kind in FEED_KINDS}
    for row in rows:
        if row.entity_type in ids and row.entity_id is not None:
            ids[row.entity_type].add(row.entity_id)
    wanted = {
        "document": (select(Document.id, Document.title).where(Document.is_private.is_(False)), Document.id, str),
        "board": (select(Entry.id, Entry.content).where(Entry.is_private.is_(False)), Entry.id, display_title),
        "reminder": (select(Reminder.id, Reminder.text), Reminder.id, str),
        "goal": (select(Goal.id, Goal.title), Goal.id, str),
        "bookmark": (select(Bookmark.id, Bookmark.title, Bookmark.url), Bookmark.id, str),
        "contact": (select(Contact.id, Contact.name).where(shown_contacts(session)), Contact.id, str),
        "recording": (select(Recording.id, Recording.title).where(Recording.deleted_at.is_(None)), Recording.id, str),
    }
    return {
        (kind, found): name(next(filter(None, words), "")).strip()
        for kind, (query, key, name) in wanted.items()
        if ids[kind]
        for found, *words in session.execute(query.where(key.in_(ids[kind])))
    }


def clear_type(session: Session, entity_type: str) -> int:
    return session.query(AuditLog).filter(AuditLog.entity_type == entity_type).delete()


def delete_fact_corrections(session: Session) -> list[AuditLog]:
    """The corrections logged when a learned fact was deleted, newest first."""
    return list(
        session.scalars(
            select(AuditLog)
            .where(AuditLog.action == "correction", AuditLog.detail.like("delete_fact:%"))
            .order_by(AuditLog.id.desc())
        ).all()
    )
