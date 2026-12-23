"""What was done on this computer to an item that came from another (review, 2026-12-22): the one question a purge asks.

An item shut in a private space on the other computer, or withdrawn from a sync folder, leaves this computer when
nobody here touched it, and is sealed where it is when someone did. "Touched" is more than the item's own lines in
the log: a drawing on the board, a comment on the document (its save writes no line), a card on the default board, a
reminder about it. What cannot be told counts as touched: a copy sealed for nothing loses nothing, a copy deleted for
nothing is gone.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tessellate.core import events, sync_state, vault
from tessellate.core.database import (
    Attachment,
    ContactNote,
    Document,
    DocumentAiEdit,
    DocumentAskTurn,
    DocumentBookmark,
    DocumentLink,
    DocumentRevision,
    Entry,
    EntryBookmark,
    GoalNote,
    NoteGroupMember,
    Reminder,
    WhiteboardNode,
)
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import manager, sync_facts
from tessellate.repo import whiteboard as whiteboard_repo

#: `client_key` prefix of a note that came from another computer.
KEY_PREFIX = "sync:"
#: The names a sync gives the versions it puts in a document's History.
MINE_BEFORE, THEIRS_KEPT = "Before the other computer's version", "The other computer's version"
#: Said of an item whose words here lost to the other computer's later ones: they are in its History and nowhere else.
CLASHED = "changed on both computers"
#: Said once of a copy that stays readable because this notebook is locked; sealed at the first sync after an unlock.
WITHHELD_KEPT = ("Made private on the other computer; still readable here until you unlock private notes on this "
                 "computer and sync again.")
#: How an older version began that line, and how a reminder's or a saved link's still does (`sync_rows`).
_KEPT_LEAD = "Made private on the other computer; "


def _by_hand(session: Session, entity_type: str, *where: Any) -> bool:
    """A line a person or Atlas here caused: not a sync, a system job or the app's own bookkeeping."""
    actor = func.coalesce(AuditLog.actor, "")
    hand = ~actor.startswith("sync:", autoescape=True) & ~actor.startswith("system:", autoescape=True) & (
        AuditLog.action.not_in(sorted(events.QUIET_ACTIONS)))
    found = select(AuditLog.id).where(AuditLog.entity_type == entity_type, *where, or_(hand, AuditLog.detail == CLASHED))
    return session.scalar(found.limit(1)) is not None


def _came(uploads: Path | None, kind: str) -> set[int]:
    """The local ids of what came by sync. With no uploads folder to read them from, none is known to have."""
    return {local for local, _ in sync_state.arrived(uploads.parent).get(kind, {}).values()} if uploads else set()


def _drawn_on(session: Session, board_id: int) -> bool:
    """Someone here drew, placed, moved or removed something on the board, or restored or laid out the whole of it."""
    lines = [row.id for row in whiteboard_repo.item_events(session, board_id)]
    return _by_hand(session, "board", AuditLog.entity_id == board_id) or any(
        _by_hand(session, kind, AuditLog.id.in_(lines[start:start + 500]))
        for start in range(0, len(lines), 500) for kind in whiteboard_repo.ITEMS)


def _shown_on(session: Session, entry_id: int) -> bool:
    """A card of the note on the default board, which no sync carries, or on a board that is this computer's or that
    someone here worked on. One that came with the other computer's own board is not this computer's work."""
    boards = set(session.scalars(select(WhiteboardNode.board_id).where(WhiteboardNode.entry_id == entry_id))) - {entry_id}
    return any(board_id is None or not _is_theirs(session, board_id) or _drawn_on(session, board_id) for board_id in boards)


def _is_theirs(session: Session, entry_id: int) -> bool:
    entry = session.get(Entry, entry_id)
    return entry is not None and (entry.client_key or "").startswith(KEY_PREFIX)


def _any_of_ours(session: Session, column: Any, where: Any, came: set[int]) -> bool:
    return any(i not in came for i in session.scalars(select(column).where(where)))


def _note_used(session: Session, entry_id: int, uploads: Path | None) -> bool:
    """A link, a card, a document, a file, a reminder, a saved link, a goal, a contact, a group or a reply made here
    that points at the note: work a purge would break, though none of it is in the note's own log."""
    papers = session.scalars(select(DocumentLink.document_id).where(DocumentLink.entry_id == entry_id)).all()
    came = _came(uploads, "document")
    return (
        _shown_on(session, entry_id)
        or any(i not in came or _by_hand(session, "document", AuditLog.entity_id == i) for i in papers)
        or sync_facts.made_here(session, entry_id)
        or _any_of_ours(session, Attachment.id, Attachment.entry_id == entry_id, _came(uploads, "file"))
        or _any_of_ours(session, Reminder.id, Reminder.entry_id == entry_id, _came(uploads, "reminder"))
        or _any_of_ours(session, EntryBookmark.bookmark_id, EntryBookmark.entry_id == entry_id, _came(uploads, "bookmark"))
        or any(session.scalar(select(func.count()).where(model.entry_id == entry_id)) for model in (GoalNote, ContactNote, NoteGroupMember))
        or any(not (key or "").startswith(KEY_PREFIX) for key in session.scalars(
            select(Entry.client_key).where(Entry.parent_id == entry_id)))
    )


def _document_used(session: Session, document_id: int, uploads: Path | None) -> bool:
    """A version saved here, an AI edit, a question asked of it, a reminder, a saved link or a sub-page made here."""
    versions = session.scalars(select(DocumentRevision.name).where(DocumentRevision.document_id == document_id))
    return (
        any(name not in (MINE_BEFORE, THEIRS_KEPT) for name in versions)
        or any(session.scalar(select(func.count()).where(model.document_id == document_id)) for model in (DocumentAiEdit, DocumentAskTurn))
        or _any_of_ours(session, Reminder.id, Reminder.document_id == document_id, _came(uploads, "reminder"))
        or _any_of_ours(session, DocumentBookmark.bookmark_id, DocumentBookmark.document_id == document_id, _came(uploads, "bookmark"))
        or _any_of_ours(session, Document.id, Document.parent_id == document_id, _came(uploads, "document"))
    )


def changed(session: Session, entity_type: str, entity_id: int, uploads: Path | None = None) -> bool:
    """A person or Atlas here changed the item (a note or board `entry`, a `document`, or a row of `sync_kinds`), or
    made something that needs it."""
    if _by_hand(session, entity_type, AuditLog.entity_id == entity_id):
        return True
    if entity_type == "document":
        return _document_used(session, entity_id, uploads)
    return entity_type == "entry" and (_note_used(session, entity_id, uploads) or _drawn_on(session, entity_id))


def said_kept(session: Session, entity_type: str, entity_id: int) -> bool:
    return session.scalar(select(AuditLog.id).where(
        AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id, AuditLog.action == "kept",
        AuditLog.detail.startswith(_KEPT_LEAD, autoescape=True)).limit(1)) is not None


def close(session: Session, row: Entry | Document, item: dict, take_back: Callable[[], bool], folder: bool) -> str:
    """What to do with this copy of a note, board or document made private on the other computer, whose words did not
    come: "purge", "seal", or the count for one that is left ("same", "waiting").

    One rule for the home network and the folder (decided 2026-12-22, for a note its author had written and another
    computer had shut away): the author itself saying so of a copy nobody here touched (`take_back`) takes it back;
    every other copy is sealed with this notebook's own key and never deleted, for the marker cannot know what is lost
    with it. That needs the key, so a locked notebook keeps it readable until the first sync after an unlock, and
    counts it as waiting; through a folder the log says so too, once. One opened here by someone who knew it had been
    made private there stays open."""
    kind = "document" if isinstance(row, Document) else "entry"
    mark = sync_facts.marks(session, [row.id], kind)[row.id]
    if row.is_private:
        sync_facts.learn(session, kind, row.id, item, mark)
        return "same"
    if sync_facts.knew(sync_facts.switches(row, mark), sync_facts.closing(item)):
        return "same"
    if take_back():
        return "purge"
    if vault.key() is not None:
        return "seal"
    if folder and not said_kept(session, kind, row.id):
        manager.log_action(session, "kept", kind, row.id, WITHHELD_KEPT)
    return "waiting"
