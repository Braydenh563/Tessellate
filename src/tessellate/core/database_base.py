"""The declarative base, the sealed column types and the registries they fill (split out of database, L-world-class-914)."""

from __future__ import annotations

import json
import re
import zlib
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime as SaDateTime,
    String,
    Text,
    TypeDecorator,
    case,
    event,
    func,
    literal_column,
    select,
    type_coerce,
)
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import (
    ColumnProperty,
    DeclarativeBase,
    Mapped,
    Session,
    column_property,
    mapped_column,
    object_session,
)

from tessellate.core import clock, text_memo



def utcnow() -> datetime:
    """Timezone-aware UTC now (datetime.utcnow is deprecated: plan §4)."""
    return datetime.now(timezone.utc)


def stamp() -> datetime:
    """A row's own time (every `default=` and `onupdate=` below). It reads
    `utcnow` by name when the row is written, not when the class is built, so
    a test's pinned clock (`tests/_clock.pin_clock`) stamps rows too."""
    return utcnow()


class DateTime(TypeDecorator):
    """A DateTime that is always UTC, and always says so.

    SQLite has no timezone type, so a plain DateTime column silently drops the
    offset on the way in and hands back a NAIVE datetime on the way out. Every
    value here is UTC, utcnow() and the API both guarantee it, but "naive"
    and "UTC" are not the same claim, and the difference reaches the user:
    FastAPI serialises a naive datetime with no offset, and JavaScript parses a
    timezone-less date-time string as LOCAL time.

    So a reminder due in five minutes came back reading ten hours overdue for a
    user in UTC+10 (user-reported). It was worse than a display bug, because
    the POST response carried the offset (SQLAlchemy returned the object still
    in memory) and only a later read from disk lost it, so it looked right
    until it didn't.

    Attaching UTC on the way out costs nothing and makes every timestamp the
    API emits unambiguous, for every table at once rather than per endpoint.
    """

    impl = SaDateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        # Normalise to UTC before storing, so a caller that passes a local
        # aware datetime doesn't quietly write a different instant.
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return clock.aware_utc(value)


class Base(DeclarativeBase):
    pass


class WorkspaceMixin:
    """Soft separation of notes and data.
    Added to every major model so querying can be scoped globally by workspace."""
    workspace_id: Mapped[str] = mapped_column(String, server_default="default", index=True, default="default")


class PermanentIds:
    """AUTOINCREMENT for a table whose id is kept elsewhere (events, links, nav history, the client): a purged
    row's id is never handed to a new row (L-general-126). `database_ids` rebuilds an older database to match."""

    __table_args__ = {"sqlite_autoincrement": True}


#: Per sealed class: the columns `SealedText` encrypts, and how to find
#: whether the row's owner is private (INBOX 1727). A document owns itself.
_SEALED_COLUMNS: dict[type, tuple[str, ...]] = {}


#: Rows a space owns outright: sealed while their space is private. Filled
#: once the classes exist (end of module); one list, never reassigned.
_SPACE_SEALED: list[type] = []
#: A space-sealed row that can also be private in its own right: class -> its flag column.
_OWN_PRIVATE: dict[type, str] = {}
#: A row sealed when the row it belongs to is: class -> (owner class, foreign key column).
_SEALED_BY_OWNER: dict[type, tuple[type, str]] = {}
__all__ = ["_OWN_PRIVATE", "_SEALED_BY_OWNER", "_SEALED_COLUMNS", "_SPACE_SEALED"]  # database.py imports all four


#: Markdown a model puts in a link reason ("The packing list is for the
#: **Lisbon trip**"): a reason is read as plain text everywhere it shows.
_REASON_LINK = re.compile(r"\[([^\]\n]{1,200})\]\([^)\n]{0,300}\)")


_REASON_MARKS = re.compile(r"\*\*|__|`|\[\[|\]\]|(?<!\w)#(?=\w)|^#+[ \t]+")


def plain_reason(text: str | None) -> str | None:
    """`text` with its markdown marks off: bold, code, a [[wiki link]], a
    [text](url) link and a #tag read as the words (audit 1030 Z42)."""
    if not text:
        return text
    return _REASON_MARKS.sub("", _REASON_LINK.sub(r"\1", text)).replace("[", "").replace("]", "")


class LinkReason(TypeDecorator):
    """`entry_links.reason`: plain text, or ciphertext on a link touching a
    private note, read back as plain text while the vault is open.

    A reason a person types ("because it names my doctor") is a sentence
    about the notes it joins, so on a link with a private end it is stored
    encrypted, like the note's content (`manager.create_link`,
    `set_link_reason`, `set_private` do the writing). Decrypting here, on
    load, means every reader of `link.reason` (the graph, the tools, the
    connections list) gets the text while unlocked and `None` while locked,
    without each one learning about ciphertext. Nothing is encrypted on the
    way in: whether a link is private is a fact about two other rows, which
    a column type cannot see.
    """

    impl = Text
    cache_ok = True
    #: Set by `core.vault` when it loads (`set_key_source`), so this module
    #: never imports the vault, which imports this one for its `Vault` row.
    #: Until then no vault can be open, and no key is exactly what it says.
    key_source = staticmethod(lambda: None)

    def process_bind_param(self, value, dialect):
        """Store what is read: a plain reason is written as `plain_reason`
        reads it, so what a caller wrote and what the row holds compare equal
        (Tidy's undo checks the stored reason against the one it wrote).
        Ciphertext goes in untouched."""
        if not value:
            return value
        from tessellate.core import crypto

        return value if crypto.is_encrypted(value) else plain_reason(value)

    def process_result_value(self, value, dialect):
        if not value:
            return value
        from tessellate.core import crypto

        if not crypto.is_encrypted(value):
            return plain_reason(value)
        key = LinkReason.key_source()
        if key is None:
            return None
        try:
            return plain_reason(crypto.decrypt(key, value))
        except crypto.DecryptionError:
            return None


class SealMe(str):
    """A value `SealedText` encrypts on the way in: the marker the private
    space hook (`_seal_private_writes`) puts on a write to a sealed row."""


class SealOrHide(SealMe):
    """A `SealMe` that, with no key at the flush (the vault locked between
    the write and the commit), is stored as the column's `locked` words
    rather than refused: a typed question (L-general-637), whose loss is a
    placeholder, not a failed turn."""


class SealedList(list):
    """A list `SealedJSON` encrypts on the way in: `SealMe` for a card's
    comment thread, which is a list, not text (L-whiteboard-204)."""


def seal_mark(value: object) -> SealMe | SealedList | None:
    """`value` marked for its sealed column to encrypt at the flush, or None when
    there is nothing to seal: not text or a list, already marked, or already
    sealed (a replay of a logged state), or empty (nothing to hide, and `has_icon`
    and `has_text` read the stored length). A list is a card's thread (L-whiteboard-204)."""
    from tessellate.core import crypto

    if isinstance(value, (str, list)) and not value and not isinstance(value, SealMe):
        return None
    if isinstance(value, list):
        return None if isinstance(value, SealedList) else SealedList(value)
    if not isinstance(value, str) or isinstance(value, SealMe) or crypto.is_encrypted(value):
        return None
    return SealMe(value)


class SealedWriteRefused(RuntimeError):
    """A sealed row was written while no key is loaded: refused rather than
    stored in the clear."""


class SealedText(TypeDecorator):
    """A document's or a board item's text, sealed when its owner is private
    (INBOX 1727): read back as plain text while the key is loaded and as
    `locked` while it is not, so every reader is unchanged, as `LinkReason`
    does for a link's reason. Whether a row is sealed is a fact about its
    owner, which a column type cannot see, so the hook marks the value
    (`SealMe`) and this type does the encryption."""

    impl = Text
    cache_ok = True

    def __init__(self, *args, locked: str = "", **kwargs):  # noqa: ANN002, ANN003
        super().__init__(*args, **kwargs)
        self.locked = locked

    def process_bind_param(self, value, dialect):
        if not isinstance(value, SealMe):
            return value
        from tessellate.core import crypto

        key = LinkReason.key_source()
        if key is None and isinstance(value, SealOrHide):
            return self.locked
        if key is None:
            raise SealedWriteRefused("a private row cannot be written while the vault is locked")
        return crypto.encrypt(key, str(value))

    def process_result_value(self, value, dialect):
        if not value:
            return value
        from tessellate.core import crypto

        if not crypto.is_encrypted(value):
            return value
        key = LinkReason.key_source()
        if key is None:
            return self.locked
        try:
            return crypto.decrypt(key, value)
        except crypto.DecryptionError:
            return self.locked


class SealedJSON(SealedText):
    """A card's comment thread (L-whiteboard-204, L-general-1105: sealed in
    place, never blanked): a JSON list as text, sealed as `SealedText` seals
    text, so the key rotation re-keys it with the rest. A sealed string written
    back as it lies (a replayed log state) is stored as it is. While the vault
    is locked a sealed thread reads as none."""

    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None or isinstance(value, str):
            return super().process_bind_param(value, dialect) if value is not None else None
        text_value = json.dumps(list(value))
        return super().process_bind_param(SealMe(text_value) if isinstance(value, SealedList) else text_value, dialect)

    def process_result_value(self, value, dialect):
        opened = super().process_result_value(value, dialect)
        if not opened:
            return None
        try:
            return json.loads(opened)
        except ValueError:
            return None


class SealedTitle(SealedText):
    """`SealedText` on a short column (`String(n)`)."""

    impl = String
    #: SQLAlchemy reads `cache_ok` from each class's own body, not the parent's: without it every
    #: query on a sealed title skipped the statement cache and warned (the E2E server log, 2026-11-11).
    cache_ok = True


def opened(value: str | None) -> str | None:
    """SQLite's `opened(...)`: a sealed name as it reads now, "" while locked."""
    return _NAME.process_result_value(value, None)


_NAME = SealedTitle(100)


class ReadableName(ColumnProperty.Comparator):
    """A name queries match, sort and group by, on a row a private space seals (L-general-4760).

    A sealed value is different ciphertext every time, so `Category.name == "Work"` would find
    nothing. Here every use of the name in a statement reads the opened one; a name that is not
    sealed is told by its first letters and never leaves SQLite."""

    def __clause_element__(self):
        from tessellate.core import crypto

        column = type_coerce(self.expressions[0], String)
        sealed = func.substr(column, 1, literal_column(str(len(crypto.PREFIX)))) == literal_column(f"'{crypto.PREFIX}'")
        return case((sealed, func.opened(column, type_=String)), else_=column)


def readable_name(length: int) -> ColumnProperty:
    """The column of a `ReadableName`."""
    return column_property(Column("name", SealedTitle(length), nullable=False), comparator_factory=ReadableName)


class EventFields:
    """A reminder that is an event (TIMELINE_PLAN 12 rows 7 and 8): `kind` is "reminder" or "event", an event
    runs from `due_at` to `end_at`. Decision 27 holds: no events table. Its place and people are the
    reminder detail's `location` and `people` (L-general-750, 751)."""

    kind: Mapped[str] = mapped_column(String(10), default="reminder")
    end_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


#: `database` imports it back.
class PackedText(TypeDecorator):
    """Text stored zlib-compressed when that is smaller (L-world-class-696):
    a revision is a whole older copy of a note, so a notebook's history was
    most of its size. A value is kept as bytes behind `_MAGIC`; text that does
    not shrink, and every row written before this type, stays plain text and
    reads back unchanged, so no migration is needed (SQLite keeps either in a
    TEXT column). Not searchable with SQL: readers filter in Python."""

    impl = Text
    cache_ok = True
    _MAGIC = b"\x01tz1"

    def process_bind_param(self, value, dialect):
        if not isinstance(value, str) or len(value) < 120:
            return value
        packed = self._MAGIC + zlib.compress(value.encode("utf-8"), 6)
        return packed if len(packed) < len(value.encode("utf-8")) else value

    def process_result_value(self, value, dialect):
        if isinstance(value, (bytes, bytearray, memoryview)) and bytes(value[:4]) == self._MAGIC:
            return zlib.decompress(bytes(value[4:])).decode("utf-8")
        return value


def paper_private(session, document_id: int | None) -> bool:  # noqa: ANN001
    """Whether document `document_id` is private (L-chat-7406): off the table itself, since a session that reads for
    the AI is shown no private document and so could not say."""
    from sqlalchemy import select

    if document_id is None:
        return False
    held = Base.metadata.tables["documents"].c
    with session.no_autoflush:
        return bool(session.scalar(select(held.is_private).where(held.id == document_id)))


def note_private(session, entry_id: int | None, seen: dict | None = None) -> bool:  # noqa: ANN001
    """Whether note `entry_id` is private (L-general-643: its files are sealed
    with it): this flush's own copy, else the table, which no space or bin
    filter hides. `Entry` is found among the mapped classes: it is defined in
    `database`, which imports this module, so it is not imported back.
    `seen` (a flush's own dict) remembers each answer, so N rows of one board ask the table once."""
    from sqlalchemy import inspect, select

    if seen is not None and entry_id in seen:
        return seen[entry_id]

    Entry = next(m.class_ for m in Base.registry.mappers if m.class_.__name__ == "Entry")  # noqa: N806

    loaded = session.identity_map.get(inspect(Entry).identity_key_from_primary_key((entry_id,)))
    if loaded is not None or entry_id is None:
        return bool(loaded is not None and loaded.is_private)
    table = Entry.__table__.c
    private = bool(session.connection().execute(select(table.is_private).where(table.id == entry_id)).scalar())
    if seen is not None:
        seen[entry_id] = private
    return private


def private_step_reminders(session, ids) -> set[int]:  # noqa: ANN001
    """Which of these reminders are a step of a goal private in its own right. Such a reminder holds the step's
    words, so it is private as the step is, as a note's reminder is with its note (`note_private`). Off the
    tables themselves: no space, bin or privacy filter may hide the goal that answers."""
    from sqlalchemy import select

    goals, steps = Base.metadata.tables["goals"], Base.metadata.tables["goal_items"]
    wanted = [i for i in ids if i is not None]
    found: set[int] = set()
    for start in range(0, len(wanted), 500):
        asked = select(steps.c.reminder_id).join(goals, goals.c.id == steps.c.goal_id)
        asked = asked.where(goals.c.is_private.is_(True), steps.c.reminder_id.in_(wanted[start : start + 500]))
        found.update(session.connection().execute(asked).scalars())
    return found


def scratch_space(session, item) -> str:  # noqa: ANN001
    """The space whose scratch board an item lies on."""
    return item.workspace_id or (session.info.get("workspace_id") if session is not None else None) or "default"


def scratch_private(session, item) -> bool:  # noqa: ANN001
    """A scratch board item of a private space: with no board note to be private with, its space says. Off the
    table itself, as `note_private` is: a shut space is not hidden from the question."""
    from sqlalchemy import select

    if item.board_id is not None:
        return False
    space = scratch_space(session, item)
    table = Base.metadata.tables["spaces"].c
    return bool(session.connection().execute(select(table.is_private).where(table.id == space)).scalar())


def logged_thread(node) -> list | str | None:  # noqa: ANN001  (a WhiteboardNode)
    """A card's thread for the board's log (`events.node_state`): one sealed
    string while its note or its board is private (L-whiteboard-204), as
    `events._item_data` seals a board item's data; a replay writes it back as
    it lies, which `SealedJSON` reads."""
    from sqlalchemy.orm import object_session

    from tessellate.core import crypto

    thread, session = node.comments, object_session(node)
    if not isinstance(thread, list) or not thread or session is None:
        return thread
    if not scratch_private(session, node) and not any(note_private(session, owner) for owner in (node.board_id, node.entry_id) if owner is not None):
        return thread
    key = LinkReason.key_source()  # the vault's key by the seam, never an import of it (a cycle)
    return crypto.encrypt(key, json.dumps(thread)) if key is not None else None


#: `session.info` key: something was sealed in this transaction.
_SEALED_NOW = "sealed_now"


@event.listens_for(Session, "after_flush")
def _row_sealed(session, flush_context):  # noqa: ANN001, ANN202
    for obj in (*session.new, *session.dirty):
        if getattr(obj, "is_private", False) and sa_inspect(obj).attrs["is_private"].history.has_changes():
            session.info[_SEALED_NOW] = True


@event.listens_for(Session, "after_commit")
def _forget_sealed_words(session):  # noqa: ANN001, ANN202
    """After the commit, not at the seal: until then another request still reads the plain text, and keeps it."""
    if session.info.pop(_SEALED_NOW, False):
        text_memo.forget()


@event.listens_for(Session, "after_soft_rollback")
def _seal_taken_back(session, previous_transaction):  # noqa: ANN001, ANN202
    session.info.pop(_SEALED_NOW, None)


def unopenable(obj: object) -> set[str]:
    """The sealed columns of a stored row whose ciphertext the key held now cannot open (another vault's, or no key).
    They load as a placeholder ("" or none), so writing that back would destroy the words: they are left as they lie."""
    from tessellate.core import crypto

    state = sa_inspect(obj)
    names = _SEALED_COLUMNS.get(type(obj), ())
    session = object_session(obj)
    if session is None or not state.has_identity or not names:
        return set()
    mapper = state.mapper
    raw = select(*(type_coerce(mapper.columns[name], Text) for name in names))
    raw = raw.where(*(column == value for column, value in zip(mapper.primary_key, state.identity)))
    with session.no_autoflush:
        stored = session.connection().execute(raw).first()
    key = LinkReason.key_source()
    closed = set()
    for name, value in zip(names, stored or ()):
        if state.attrs[name].history.has_changes() or not crypto.is_encrypted(value):
            continue
        try:
            if key is None:
                closed.add(name)
            else:
                crypto.decrypt(key, value)
        except crypto.DecryptionError:
            closed.add(name)
    return closed
