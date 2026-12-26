"""A board's own data sealed with it: its objects, sketches, their logged
states and its cached picture (L-whiteboard-163). Its own module so that
`manager_private` (every route that makes a board private) and
`private_space` (a board joining a private space) both reach it without
importing each other (`tests/test_import_module_cycles.py`)."""

from __future__ import annotations

import json

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session, object_session
from sqlalchemy.orm.attributes import InstrumentedAttribute

from tessellate.core.database import (
    Entry,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
    note_private,
    seal_row,
    unseal_row,
)
from tessellate.core.database_models_more import AuditLog

#: The column itself, for a query that selects or filters on it. The one name
#: for it outside `core/database.py` (`tests/test_private_board_settings_164.py`
#: counts every other `.board_settings`).
SETTINGS_COLUMN: InstrumentedAttribute = Entry.board_settings


def settings_of(entry: Entry | None) -> dict:
    """A board's settings (type, layout, layers, background, theme, ...) as a
    dict: sealed in the row while it is private (L-whiteboard-164), so this is
    the one reader. Empty for a note, for text that does not parse, and while
    the vault is locked (the column then reads as its locked value)."""
    if entry is None:
        return {}
    return parse_settings(entry.board_settings)


def parse_settings(text_value: str | None) -> dict:
    """A settings column's text as a dict; tolerant of every shape."""
    try:
        parsed = json.loads(text_value or "{}")
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def settings_text(entry: Entry) -> str | None:
    """The settings as the column reads them: the text, `None` for none."""
    return entry.board_settings


def store_settings(entry: Entry, settings: dict) -> None:
    """Write a board's settings. A private board's go in sealed at the flush
    (`database._seal_private_writes`); locked, the flush refuses."""
    entry.board_settings = json.dumps(settings)


def put_settings_text(entry: Entry, value: str | None) -> None:
    """Write the column's text as it came (a copy, a sync, a restore)."""
    entry.board_settings = value


def raw_settings(entry: Entry) -> str | None:
    """The stored text, ciphertext as it lies for a private board, readable
    or not: what a sync carries, so a private board's settings never leave
    in the clear."""
    session = object_session(entry)
    if session is None:
        return None
    return session.connection().execute(text("SELECT board_settings FROM entries WHERE id = :i"), {"i": entry.id}).scalar()


def seal_plain_settings(session: Session) -> int:
    """Existing private boards whose settings still lie in the clear are
    sealed (L-whiteboard-164). Needs the vault key, which no migration at
    launch has, so `manager_private` runs it when a session is granted the
    key; idempotent and one query when there is nothing to do. The caller
    commits. Returns the boards sealed."""
    from tessellate.core import crypto, vault

    key = vault.key()
    if key is None:
        return 0
    rows = session.connection().execute(
        text("SELECT id, board_settings FROM entries WHERE is_private = 1 AND is_board = 1 AND board_settings IS NOT NULL")
    ).fetchall()
    sealed = 0
    for board_id, value in rows:
        if not value or crypto.is_encrypted(value):
            continue
        session.connection().execute(
            text("UPDATE entries SET board_settings = :v WHERE id = :i"), {"v": crypto.encrypt(key, value), "i": board_id}
        )
        sealed += 1
    return sealed


def _board_items(session: Session, board_id: int) -> list:
    rows: list = list(session.scalars(select(WhiteboardSketch).where(WhiteboardSketch.board_id == board_id)))
    rows += list(session.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == board_id)))
    rows += list(session.scalars(select(WhiteboardNode).where(WhiteboardNode.board_id == board_id)))  # their threads (L-whiteboard-204)
    return rows


def _forget_thumb(*board_ids: int) -> None:
    """A board's cached picture is the board in the clear."""
    from tessellate.core import board_thumbs

    board_thumbs.forget(board_thumbs.data_dir_source(), list(board_ids))


def seal_board_items(session: Session, entry: Entry, key: bytes, *, hide_log: bool = False) -> None:
    """A board or map turned private: its existing objects and sketches, their
    logged states and its cached picture. `manager_private.set_private` calls
    this for every route that makes a board private (L-whiteboard-163).
    `hide_log`: a private space also stops the board's own lines naming it."""
    session.flush()
    seal_row(entry, every_column=True)  # L-whiteboard-164: its settings
    for item in _board_items(session, entry.id):
        seal_row(item, every_column=True)
    _item_log(session, entry.id, key, seal=True)
    _settings_log(session, entry.id, key, seal=True)
    if hide_log:
        session.execute(
            update(AuditLog)
            .where(AuditLog.entity_type == "board", AuditLog.entity_id == entry.id)
            .values(detail="a private board", payload=None)
        )
    _forget_thumb(entry.id)


def unseal_board_items(session: Session, entry: Entry, key: bytes) -> None:
    """The reverse: its objects, sketches and their logged states written back
    plain, so an undo or replay never writes a sealed value into an open board."""
    session.flush()
    unseal_row(entry)
    for item in _board_items(session, entry.id):
        if not (isinstance(item, WhiteboardNode) and note_private(session, item.entry_id)):  # a private note's card stays sealed
            unseal_row(item)
    _item_log(session, entry.id, key, seal=False)
    _settings_log(session, entry.id, key, seal=False)


def _item_log(session: Session, board_id: int, key: bytes, *, seal: bool) -> None:
    """The board's items' logged states carry their text: sealed with it and
    opened with it. Only the rows naming this board are loaded (SQL filter)."""
    from tessellate.core import crypto
    from tessellate.repo import whiteboard as whiteboard_repo

    for row in whiteboard_repo.logged_rows_on(session, ["whiteboard_sketch", "whiteboard_object"], board_id):
        payload = row.payload if isinstance(row.payload, dict) else None
        if not payload:
            continue
        changed = {}
        for side in ("before", "after"):
            state = payload.get(side)
            if not (isinstance(state, dict) and state.get("board_id") == board_id and isinstance(state.get("data"), str)):
                continue
            data = state["data"]
            if seal and not crypto.is_encrypted(data):
                changed[side] = {**state, "data": crypto.encrypt(key, data)}
            elif not seal and crypto.is_encrypted(data):
                changed[side] = {**state, "data": crypto.decrypt(key, data)}
        if changed:
            row.payload = {**payload, **changed}
    cards = whiteboard_repo.logged_rows_on(session, ["whiteboard_node"], board_id)
    _thread_log(session, cards, key, seal=seal, board_id=board_id)


def _thread_log(session: Session, rows: list, key: bytes, *, seal: bool, board_id: int | None = None) -> None:
    """A card's logged states carry its thread (L-whiteboard-204): sealed as one
    string with the card and opened with it."""
    for row in rows:
        payload = row.payload if isinstance(row.payload, dict) else None
        changed = {}
        for side in ("before", "after"):
            state = (payload or {}).get(side)
            if not isinstance(state, dict) or (board_id is not None and state.get("board_id") != board_id):
                continue
            # Opening a board's log leaves a private note's card sealed.
            if not seal and board_id is not None and note_private(session, state.get("entry_id")):
                continue
            thread = _thread_turned(state.get("comments"), key, seal=seal)
            if thread is not None:
                changed[side] = {**state, "comments": thread}
        if changed:
            row.payload = {**payload, **changed}


def _thread_turned(thread: object, key: bytes, *, seal: bool) -> list | str | None:
    """A logged thread sealed or opened, or None when it is already as asked (or cannot be opened)."""
    from tessellate.core import crypto

    if seal:
        return crypto.encrypt(key, json.dumps(thread)) if isinstance(thread, list) and thread else None
    if not (isinstance(thread, str) and crypto.is_encrypted(thread)):
        return None
    try:
        return json.loads(crypto.decrypt(key, thread))
    except (crypto.DecryptionError, ValueError):
        return None


def seal_card_threads(session: Session, entry: Entry, key: bytes, *, seal: bool) -> None:
    """The note turned private or ordinary: the threads of the cards that show
    it, and their logged states, follow it (L-whiteboard-204; L-general-1105:
    sealed in place, never blanked). A card on a private board stays sealed."""
    from tessellate.repo import whiteboard as whiteboard_repo

    session.flush()
    cards = list(session.scalars(select(WhiteboardNode).where(WhiteboardNode.entry_id == entry.id)))
    for card in cards:
        if seal:
            seal_row(card, every_column=True)
        elif not note_private(session, card.board_id):
            unseal_row(card)
    if seal and cards:  # each board's picture was drawn with the note's words on its card (0: the default board)
        _forget_thumb(*{card.board_id or 0 for card in cards})
    open_ids = [card.id for card in cards if seal or not note_private(session, card.board_id)]
    if open_ids:
        _thread_log(session, whiteboard_repo.events_of(session, "whiteboard_node", open_ids), key, seal=seal)



#: The one field a sealed side of a board's own logged change holds.
SEALED_SIDE = "sealed"


def _settings_log(session: Session, board_id: int, key: bytes, *, seal: bool) -> None:
    """The board's own logged changes carry its settings (layer names, the
    background's file) in `before` and `after`: each side is sealed whole with
    the board and opened with it (L-whiteboard-166). A side the key cannot
    open (an older vault's) stays as it lies."""
    from tessellate.core import crypto

    rows = session.scalars(
        select(AuditLog).where(AuditLog.entity_type == "board", AuditLog.entity_id == board_id, AuditLog.payload.is_not(None))
    )
    for row in rows:
        payload = row.payload if isinstance(row.payload, dict) else None
        if not payload:
            continue
        changed = {}
        for side in ("before", "after"):
            state = payload.get(side)
            if not isinstance(state, dict):
                continue
            cipher = state.get(SEALED_SIDE)
            if seal and not (isinstance(cipher, str) and crypto.is_encrypted(cipher)):
                changed[side] = {SEALED_SIDE: crypto.encrypt(key, json.dumps(state))}
            elif not seal and isinstance(cipher, str) and crypto.is_encrypted(cipher):
                try:
                    opened = json.loads(crypto.decrypt(key, cipher))
                except (crypto.DecryptionError, ValueError):
                    continue
                if isinstance(opened, dict):
                    changed[side] = opened
        if changed:
            row.payload = {**payload, **changed}


#: Names other modules read through this one (a re-export is not an unused import).
__all__ = ["SETTINGS_COLUMN"]
