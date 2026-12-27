"""The activity log's copies of words that have since become private.

`event_words.kept` keeps a private item's words out of the log as a row is
written. A row written while the item was ordinary still holds them: a
reminder's text, a link's title, the name of a file on a note, the address a
note was clipped from. `/audit`, the Library's Activity and the CSV print those
rows whatever is locked, so sealing the item words them again here. The rows
stay (that something happened is still the log's to say), the words go.
"""

from __future__ import annotations

import json

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from tessellate.core import crypto, event_words, vault
from tessellate.entry import private_map
from tessellate.core.database import Bookmark, Category, Conversation, Entry, Goal, NoteGroup, Recording, Reminder
from tessellate.core.database_models_more import AuditLog

#: What a space owns that the log names by its words: class -> the log's entity type.
#: A contact is logged by id only, an upload not at all, a document and a board by their own sealing.
_NAMED_ROWS = {Reminder: "reminder", Bookmark: "bookmark", Recording: "recording", Conversation: "conversation", Category: "category", NoteGroup: "group", Goal: "goal"}
#: Ids per statement: SQLite's bound-variable limit.
_BATCH = 500


def hide_rows(session: Session, rows: list) -> None:
    """The lines about these reminders, links, recordings and chats, which a private space now seals. Its scratch
    board items' lines name no words in their detail, and their saved states are sealed, not dropped: the board's
    history and Undo read them back."""
    for name, entity_type in (("WhiteboardNode", "whiteboard_node"), ("WhiteboardSketch", "whiteboard_sketch"), ("WhiteboardObject", "whiteboard_object")):
        ids = [row.id for row in rows if type(row).__name__ == name]
        for start in range(0, len(ids), _BATCH):
            _seal_states(session, entity_type, ids[start : start + _BATCH])
    for model, entity_type in _NAMED_ROWS.items():
        ids = [row.id for row in rows if isinstance(row, model)]
        label = event_words.PRIVATE_LABELS[entity_type]
        for start in range(0, len(ids), _BATCH):
            session.execute(
                update(AuditLog)
                .where(
                    AuditLog.entity_type == entity_type,
                    AuditLog.entity_id.in_(ids[start : start + _BATCH]),
                    or_(AuditLog.detail.is_distinct_from(label), AuditLog.payload.is_not(None)),
                )
                .values(detail=label, payload=None)
            )


def _seal_states(session: Session, entity_type: str, ids: list[int]) -> None:
    """The words in these board items' saved states, sealed as `events` seals a private item's. No key, no words."""
    lines = select(AuditLog).where(AuditLog.entity_type == entity_type, AuditLog.entity_id.in_(ids), AuditLog.payload.is_not(None))
    key = vault.key()
    for line in session.scalars(lines):
        sealed = _sealed(line.payload, key)
        if sealed != line.payload:
            line.payload = sealed


def _sealed(value, key: bytes | None):  # noqa: ANN001, ANN202  (any JSON)
    """`value` with every readable `data` and `comments` in it sealed."""
    if isinstance(value, list):
        return [_sealed(one, key) for one in value]
    if not isinstance(value, dict):
        return value
    return {name: _sealed_words(one, key) if name in ("data", "comments") else _sealed(one, key) for name, one in value.items()}


def _sealed_words(words, key: bytes | None):  # noqa: ANN001, ANN202
    if not words or crypto.is_encrypted(words):
        return words
    if key is None:
        return "" if isinstance(words, str) else None
    return crypto.encrypt(key, words if isinstance(words, str) else json.dumps(words))


def hide_notes(session: Session, entry_id: int | None = None) -> int:
    """The lines that hold a private note's words (`event_words.names_words`): one note's, or every
    private note's (the sweep after an unlock, for rows an older version left). How many."""
    private = select(Entry.id).where(Entry.is_private.is_(True))
    whose = AuditLog.entity_id == entry_id if entry_id is not None else AuditLog.entity_id.in_(private)
    if entry_id is None:  # and the lines that quote those notes' reminders
        hide_rows(session, list(session.scalars(select(Reminder).where(Reminder.entry_id.in_(private)))))
    done = session.execute(
        update(AuditLog)
        .where(
            AuditLog.entity_type == "entry",
            whose,
            AuditLog.detail != event_words.PRIVATE_NOTE_LABEL,
            or_(
                AuditLog.action.in_(event_words.WORDED_NOTE_ACTIONS),
                *(AuditLog.detail.startswith(lead, autoescape=True) for lead in event_words.WORDED_NOTE_LEADS),
            ),
        )
        .values(detail=event_words.PRIVATE_NOTE_LABEL)
        .execution_options(synchronize_session="fetch")
    )
    return (done.rowcount or 0) + private_map.scrub(session, entry_id)
