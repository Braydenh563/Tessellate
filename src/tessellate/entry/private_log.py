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

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from tessellate.core import crypto, event_words, vault
from tessellate.entry import private_map
from tessellate.core.database import (
    Bookmark, Category, Conversation, Entry, Goal, NoteGroup, Recording, Reminder, Space, WhiteboardNode, WhiteboardObject, WhiteboardSketch, note_private,
)
from tessellate.core.database_models_more import AuditLog

#: What a space owns that the log names by its words: class -> the log's entity type.
#: A contact is logged by id only, an upload not at all, a document and a board by their own sealing.
_NAMED_ROWS = {Reminder: "reminder", Bookmark: "bookmark", Recording: "recording", Conversation: "conversation", Category: "category", NoteGroup: "group", Goal: "goal"}
#: The log's name for each kind of board item, and its table.
_BOARD_TABLES = {"whiteboard_node": WhiteboardNode.__table__, "whiteboard_sketch": WhiteboardSketch.__table__, "whiteboard_object": WhiteboardObject.__table__}
#: Ids per statement: SQLite's bound-variable limit.
_BATCH = 500


def hide_rows(session: Session, rows: list) -> None:
    """The lines about these reminders, links, recordings and chats, which a private space now seals. Its scratch
    board items' lines name no words in their detail, and their saved states are sealed, not dropped: the board's
    history and Undo read them back."""
    for entity_type, ids in _board_items(rows):
        for start in range(0, len(ids), _BATCH):
            _reword_states(session, entity_type, ids[start : start + _BATCH], sealed_words)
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


def show_rows(session: Session, rows: list) -> None:
    """These board items are ordinary again, and their saved states with them: Restore writes a state into the row as it
    lies, and a sealed one was ciphertext in an ordinary board. The other lines keep the label: their words are gone."""
    for entity_type, ids in _board_items(rows):
        for start in range(0, len(ids), _BATCH):
            _reword_states(session, entity_type, ids[start : start + _BATCH], opened_words)


def _board_items(rows: list) -> list[tuple[str, list[int]]]:
    """The log's name for each kind of board item in `rows`, and their ids."""
    return [(entity_type, [row.id for row in rows if getattr(row, "__table__", None) is table]) for entity_type, table in _BOARD_TABLES.items()]


def _reword_states(session: Session, entity_type: str, ids: list[int], words) -> None:  # noqa: ANN001  (one value's new form)
    """These board items' saved states with `words` done to every text in them."""
    lines = select(AuditLog).where(AuditLog.entity_type == entity_type, AuditLog.entity_id.in_(ids), AuditLog.payload.is_not(None))
    key = vault.key()
    for line in session.scalars(lines):
        now = reworded(line.payload, key, words)
        if now != line.payload:
            line.payload = now


def reworded(value, key: bytes | None, words, of=lambda _state: True):  # noqa: ANN001, ANN201  (any JSON)
    """`value` with `words` done to the `data` and `comments` of every saved state in it that `of` takes. However deep:
    a branch's delete lists its topics under `subtree`, and a Tidy its befores and afters."""
    if isinstance(value, list):
        return [reworded(one, key, words, of) for one in value]
    if not isinstance(value, dict):
        return value
    if "board_id" in value and not of(value):
        return value
    return {name: words(name, one, key) if name in ("data", "comments") else reworded(one, key, words, of) for name, one in value.items()}


def hide_scratch(session: Session, space_id: str) -> None:
    """The saved states of what ever lay on this space's scratch board, sealed: also of what was deleted or moved since,
    which has no row there for `hide_rows` to go by."""
    _reword_scratch(session, space_id, sealed_words)


def show_scratch(session: Session, space_id: str) -> None:
    """The space is ordinary again, and those states with it."""
    _reword_scratch(session, space_id, opened_words)


def _reword_scratch(session: Session, space_id: str, words) -> None:  # noqa: ANN001  (one value's new form)
    key = vault.key()
    if key is None:
        return
    named = func.json_tree(AuditLog.payload).table_valued("key", "atom", "type")
    says = lambda *what: select(1).select_from(named).where(*what).exists()  # noqa: E731
    #: A state from before it named its space: one of an item that is still there is of that item's.
    unnamed = says(named.c.key == "board_id", named.c.type == "null") & ~says(named.c.key == "workspace_id")
    #: Of one that is gone nothing says whose it was. Sealed in doubt, and opened again once no space is private.
    others = session.scalar(select(Space.id).where(Space.is_private.is_(True), Space.id != space_id).limit(1))
    doubt = space_id if words is sealed_words or others is None else None
    lines = select(AuditLog).where(
        AuditLog.entity_type.in_((*_BOARD_TABLES, "board")), AuditLog.payload.is_not(None),
        says(named.c.key == "workspace_id", named.c.atom == space_id) | unnamed,
    )
    for line in session.scalars(lines).all():
        table = _BOARD_TABLES.get(line.entity_type)
        now_in = table is not None and session.connection().execute(select(table.c.workspace_id).where(table.c.id == line.entity_id)).scalar()

        def of(state: dict, home: str | None = now_in or doubt) -> bool:
            if state["board_id"] is not None or state.get("workspace_id", home) != space_id:
                return False
            return words is sealed_words or not note_private(session, state.get("entry_id"))  # a private note's card stays sealed

        now = reworded(line.payload, key, words, of)
        if now != line.payload:
            line.payload = now


def sealed_words(_name: str, words, key: bytes | None):  # noqa: ANN001, ANN202
    """Sealed as `events` seals a private item's. No key, no words."""
    if not words or crypto.is_encrypted(words):
        return words
    if key is None:
        return "" if isinstance(words, str) else None
    return crypto.encrypt(key, words if isinstance(words, str) else json.dumps(words))


def opened_words(name: str, words, key: bytes | None):  # noqa: ANN001, ANN202
    """The reverse; what this key does not open stays as it is."""
    if key is None or not crypto.is_encrypted(words):
        return words
    try:
        text = crypto.decrypt(key, words)
    except crypto.DecryptionError:
        return words
    return json.loads(text) if name == "comments" else text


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
