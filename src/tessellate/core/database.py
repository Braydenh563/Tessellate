"""SQLAlchemy ORM models and the session hooks (the engine, the migrations and the session factory are `core/database_manager.py`).

The full MVP schema (build plan §5) is created up front, tables the
AI needs later (embeddings, entry_links) are cheap to have from day
one and painful to retrofit.

Schema upgrades: once real user data exists, "delete the db" stops
being acceptable, so `database_manager.DatabaseManager` does additive auto-migration,
any column that exists in the models but not in the on-disk database
is added with ALTER TABLE at startup. Renames/removals would still
need a real migration tool, so don't do those casually.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import (
    Boolean,
    or_,
    true,
    ForeignKey,
    Integer,
    JSON,
    Float,
    LargeBinary,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    event,
    func,
    inspect as sa_inspect,
    select,
)
from sqlalchemy.orm import (
    Mapped,
    Session,
    column_property,
    mapped_column,
    object_session,
    with_loader_criteria,
)
from sqlalchemy.orm.attributes import flag_modified

from tessellate.core import changed
from tessellate.core.actor import ACTOR_AGENT_PREFIX, current_actor
from tessellate.core.filed import SEALED as FILED, Filed
from tessellate.core.packed_vector import PackedVector
from tessellate.core.photo_marks import PhotoMarks
from tessellate.core.write_counts import NOTES_WRITTEN, UNCOUNTED, WRITTEN_MODELS, note_commit, notes_written_since, writes, writes_total
from tessellate.core.database_base import (  # callers and tests read them here
    Base,
    DateTime,
    LinkReason,
    PackedText,
    private_step_reminders,
    SealedText,
    SealedTitle, readable_name,
    PermanentIds, EventFields,
    WorkspaceMixin,
    _OWN_PRIVATE, _SEALED_BY_OWNER, _SEALED_COLUMNS, _SPACE_SEALED, unopenable,
    logged_thread, note_private, paper_private,
    seal_mark,
    plain_reason,
    stamp,
    utcnow,
)



@contextmanager
def impersonate_workspace(session: Session, workspace_id: str):
    """Run a block of code as if in a specific workspace."""
    old = session.info.get("workspace_id")
    session.info["workspace_id"] = workspace_id
    try:
        yield
    finally:
        if old is None:
            del session.info["workspace_id"]
        else:
            session.info["workspace_id"] = old




#: The character every escaped LIKE pattern in this app declares.
#: A backslash is SQLite's own convention and the one SQLAlchemy passes
#: straight through in `escape=`.
LIKE_ESCAPE = "\\"


def like_escape(text: str) -> str:
    # Raw, because the docstring below quotes `\%` as the pattern a caller
    # ends up with, and a plain docstring makes that an invalid escape
    # sequence: a SyntaxWarning on every import, in a file every module
    # imports.
    r"""User text, made safe to put inside a LIKE pattern.

    `%` and `_` are wildcards in LIKE, and nothing in a search box says so.
    Searching for `100%` matched every row in the table, `a_b` matched `axb`,
    and a tag filter for `50%` returned the whole notebook: not injection (the
    value is still a bound parameter) but a search that quietly answers a
    different question than the one asked. WORLD_CLASS_PLAN section 12, S7,
    which counted the sites.

    The backslash is escaped first, or escaping `%` would double-escape the
    backslash this function itself inserts and `\%` would come out as a
    literal backslash followed by a wildcard.

    **Every caller must also pass `escape=LIKE_ESCAPE`**, because a pattern
    containing `\%` means "a literal percent" only when the statement says
    what the escape character is; without it SQLite reads the backslash as an
    ordinary character and the search finds nothing at all. That pairing is
    what `tests/test_like_escaping.py` checks at every call site, since the
    two halves are in different lines and only one of them is visibly wrong.
    """
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Space(Base):
    """A workspace container for entries."""
    __tablename__ = "spaces"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    icon: Mapped[str] = mapped_column(String, nullable=False, default="ph-circles-four")
    #: Keep this space's contents out of "All spaces".
    #: Asked for directly: "how do I hide a specific space's notes and
    #: images/documents etc, all the content from the 'all spaces' space if I
    #: wish??" There was no way, `Space` carried only id/name/icon, and
    #: "all" simply switched the workspace filter off, so it showed
    #: everything with no exclusion path at all.
    #:
    #: **A view filter, not a privacy boundary.** The space stays completely
    #: usable when selected directly; this only decides whether its rows join
    #: the everything-view. Anything that must actually be unreadable is what
    #: the private-note vault is for.
    hidden_from_all: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    #: A private space (INBOX 1727): membership is the privacy. Everything in
    #: it is sealed under the vault key, and its rows are out of every read
    #: until this session opens the private spaces (`core/spacelock.py`).
    is_private: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")


def workspace_scoped_models() -> tuple[type, ...]:
    """Every mapped class that carries WorkspaceMixin.

    Discovered from the mapper registry instead of hand-listed, so
    delete_space's "reassign every workspace-scoped row to default" pass
    (routes_spaces.py) can't silently skip a model that gets WorkspaceMixin
    added after this list was last updated, a class missed there leaves
    rows pointing at a space id that no longer exists, which reads back as
    data that just vanished.
    """
    return tuple(
        mapper.class_
        for mapper in Base.registry.mappers
        if issubclass(mapper.class_, WorkspaceMixin)
    )

#: `session.info` key: sync is reading, and must know of the sealed rows it keeps home (`carrying_sealed`).
CARRIES_SEALED = "carries_sealed"


@contextmanager
def carrying_sealed(session: Session) -> Iterator[None]:
    """For sync alone: with a shut goal left out, the other computer is told nothing and keeps its readable copy.
    What it reads stays ciphertext without the key, and none of it is sent."""
    old = session.info.get(CARRIES_SEALED)
    session.info[CARRIES_SEALED] = True
    try:
        yield
    finally:
        session.info[CARRIES_SEALED] = old


def _hide_private_goals(execute_state) -> None:  # noqa: ANN001
    """A private goal, its own or its space's, is out of every read while the vault is shut, request or no
    request (an MCP client, a background job), and out of an outside agent's tool call even when it is open,
    as a private note reads as missing to one. Its title would only read "A private goal", but the day, the
    ticks and the counts would still be told."""
    actor = current_actor()
    outside = actor.startswith(ACTOR_AGENT_PREFIX) and not actor.startswith(f"{ACTOR_AGENT_PREFIX}api@")
    if execute_state.session.info.get(CARRIES_SEALED) or (LinkReason.key_source() is not None and not outside):
        return
    goals, spaces = Goal.__table__, Space.__table__
    private = select(spaces.c.id).where(spaces.c.is_private.is_(True))
    shut = select(goals.c.id).where(or_(goals.c.is_private.is_(True), goals.c.workspace_id.in_(private)))
    execute_state.statement = execute_state.statement.options(
        with_loader_criteria(Goal, Goal.is_private.is_(False), include_aliases=True),
        with_loader_criteria(Goal, or_(Goal.workspace_id.is_(None), Goal.workspace_id.notin_(private)), include_aliases=True),
        with_loader_criteria(GoalItem, GoalItem.goal_id.notin_(shut), include_aliases=True),
    )


@event.listens_for(Session, "do_orm_execute")
def _add_workspace_filter(execute_state):
    # Organisation, not a boundary (SECURITY.md, audit 1028 K16): this narrows
    # ORM selects to the space the request's X-Workspace-ID names; a `session.get`
    # identity hit or a raw `text()` statement is not narrowed, and the header is
    # the caller's own. A feature that needs a space to be private has to enforce it.
    # Only filter if the statement is a select() or similar ORM statement
    if execute_state.is_select or execute_state.is_update or execute_state.is_delete:
        # INBOX 1727: a locked private space is out of every read, whatever
        # space the request names (`deps._seal_private_spaces` sets the ids).
        sealed = execute_state.session.info.get("sealed_workspaces")
        if sealed:
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(
                    WorkspaceMixin,
                    lambda cls: or_(cls.workspace_id.is_(None), cls.workspace_id.notin_(sealed)) if cls is Goal else cls.workspace_id.notin_(sealed),
                    include_aliases=True
                )
            )
            # A step has no space of its own: it is out of reach with its goal (L-general-8440).
            goals = Goal.__table__
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(GoalItem, GoalItem.goal_id.notin_(select(goals.c.id).where(goals.c.workspace_id.in_(sealed))), include_aliases=True)
            )
        _hide_private_goals(execute_state)
        workspace_id = execute_state.session.info.get("workspace_id")
        if workspace_id and workspace_id != "all":
            # Add criteria to all entities that have a workspace_id column
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(
                    WorkspaceMixin,
                    lambda cls: true() if cls is EntryLink else or_(cls.workspace_id.is_(None), cls.workspace_id == workspace_id) if cls is Goal
                    else cls.workspace_id == workspace_id,
                    include_aliases=True
                ),
                # A link is the user's own and is never dropped by a move
                # (L-world-class-22): it reads from either end's space, so a
                # link between two spaces shows on both notes.
                with_loader_criteria(
                    EntryLink,
                    lambda cls: or_(
                        cls.workspace_id == workspace_id,
                        cls.source_entry_id.in_(select(Entry.id).where(Entry.workspace_id == workspace_id)),
                        cls.target_entry_id.in_(select(Entry.id).where(Entry.workspace_id == workspace_id)),
                    ),
                    include_aliases=True
                ),
            )
        elif workspace_id == "all":
            # "All spaces" means every space that has not opted out. A space
            # marked `hidden_from_all` stays fully usable when it is selected
            # directly; it just does not pour its notes, files and boards
            # into the everything-view.
            #
            # The ids are resolved once per request by `get_session` and
            # cached in `session.info` rather than queried here: this handler
            # runs for *every* statement, so a query inside it would both
            # multiply the work and re-enter this same event.
            hidden = execute_state.session.info.get("hidden_workspaces")
            if hidden:
                execute_state.statement = execute_state.statement.options(
                    with_loader_criteria(
                        WorkspaceMixin,
                        lambda cls: or_(cls.workspace_id.is_(None), cls.workspace_id.notin_(hidden)) if cls is Goal else cls.workspace_id.notin_(hidden),
                        include_aliases=True
                    )
                )

#: `session.info` key that lets a block read binned documents and reminders (`including_binned`).
INCLUDE_BINNED = "include_binned"


@event.listens_for(Session, "do_orm_execute")
def _hide_binned(execute_state):
    """A binned document, reminder, recording, bookmark, goal or contact is out of every read (WORLD_CLASS_PLAN
    5 item 10): the bin's own routes ask for them with `including_binned`.
    Selects only: a bulk UPDATE or DELETE that names them by id still reaches
    them, which is what a purge's clean-up needs."""
    if not execute_state.is_select or execute_state.session.info.get(INCLUDE_BINNED):
        return
    execute_state.statement = execute_state.statement.options(
        *(with_loader_criteria(kind, kind.deleted_at.is_(None), include_aliases=True) for kind in (Document, Reminder, Recording, Bookmark, Goal, Contact))
    )


@contextmanager
def including_binned(session: Session) -> Iterator[Session]:
    """Read binned documents and reminders too, for the length of a block."""
    old = session.info.get(INCLUDE_BINNED)
    session.info[INCLUDE_BINNED] = True
    try:
        yield session
    finally:
        if old is None:
            session.info.pop(INCLUDE_BINNED, None)
        else:
            session.info[INCLUDE_BINNED] = old


#: `session.info` key: the private space ids, read once when a request opens
#: its session (`deps._seal_private_spaces`); dropped when a space is written.
PRIVATE_SPACES = "private_spaces"


def _private_space_ids(session: Session) -> set[str]:
    cached = session.info.get(PRIVATE_SPACES)
    if cached is not None:
        return set(cached)
    with session.no_autoflush:
        return set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))


@event.listens_for(Session, "before_flush")
def _forget_private_spaces(session, flush_context, instances):
    """A space written in this flush may have changed which are private."""
    if any(isinstance(obj, Space) for obj in (*session.new, *session.dirty, *session.deleted)):
        session.info.pop(PRIVATE_SPACES, None)


@event.listens_for(Session, "before_flush")
def _stamp_edited_at(session, flush_context, instances):
    """Every write that changes a saved note's text stamps `Entry.edited_at`
    in this one place (L570), so an AI-tool edit, an import over an existing
    note and a duplicate merge are covered as well as the edit routes, and
    `lexical_filing` can key its changed-since read on it. Not an insert (a
    new note is "never edited"), not a privacy toggle (sealing rewrites
    `content` with ciphertext), not an access_count bump, filing or a pin:
    only `content` is read here. Tag and category edits still stamp through
    `manager.mark_edited`, which the AI's own filing must not call."""
    for obj in session.dirty:
        if not isinstance(obj, Entry) or obj in session.new:
            continue
        attrs = sa_inspect(obj).attrs
        if attrs["edited_at"].history.has_changes():
            continue
        if attrs["content"].history.has_changes() and not attrs["is_private"].history.has_changes():
            obj.edited_at = utcnow()


def _sealed_by_space(session: Session, obj: object, private_spaces: set | None) -> bool:
    """A row its space seals, or its own flag, or the private note it is kept in."""
    # Before `_set_workspace` has stamped a new row: the request's space.
    # A goal with no space is in none: it is never taken for the request's.
    space = obj.workspace_id if isinstance(obj, Goal) else obj.workspace_id or session.info.get("workspace_id") or "default"
    private = space in (_private_space_ids(session) if private_spaces is None else private_spaces)
    flag = _OWN_PRIVATE.get(type(obj))  # private in its own right: a picture in a private note (L-general-784), a contact
    if flag:
        return private or bool(getattr(obj, flag))
    #: A reminder can be set on a private note while locked (it rings either way): the unlock seals it.
    keyed = isinstance(obj, Attachment) or (isinstance(obj, Reminder) and LinkReason.key_source() is not None)
    if private or not keyed:
        return private
    if isinstance(obj, Reminder):  # its words follow a private goal's step and a private document (L-chat-7406) too
        if private_step_reminders(session, [obj.id]) or paper_private(session, obj.document_id):
            return True
    return note_private(session, obj.entry_id)  # L-general-643


def _sealed_owner_private(session: Session, obj: object, private_spaces: set | None = None, boards: dict | None = None) -> bool:
    if isinstance(obj, tuple(_SPACE_SEALED)):
        return _sealed_by_space(session, obj, private_spaces)
    if isinstance(obj, (Document, Entry)):
        return bool(obj.is_private)
    if isinstance(obj, (PageRead, BinnedReading)):  # a file's words go where the file goes
        model = Attachment if obj.kind == "attachment" else MediaUpload
        with impersonate_workspace(session, ""):
            owner = session.get(model, obj.source_id)
        return owner is not None and _sealed_by_space(session, owner, private_spaces)
    link = _SEALED_BY_OWNER.get(type(obj))  # a document's revision, a contact's interaction (its space found here if not given)
    if link is not None:
        owner = session.get(link[0], getattr(obj, link[1])) if getattr(obj, link[1]) is not None else None
        return owner is not None and _sealed_owner_private(session, owner, private_spaces, boards)
    #: A scratch board item has no board to be private with: its own space says (it was stored readable).
    if isinstance(obj, (WhiteboardNode, WhiteboardSketch, WhiteboardObject)) and obj.board_id is None and _sealed_by_space(session, obj, private_spaces):
        return True
    owners = {getattr(obj, "board_id", None), getattr(obj, "entry_id", None)} - {None}  # a board item, a note's revision (L-general-779), a card's thread (L-whiteboard-204)
    return any(note_private(session, owner, boards) for owner in owners)


def seal_row(obj: object, *, every_column: bool = False) -> None:
    """Mark `obj`'s sealed columns for encryption at the next flush: the
    ones that changed, or all of them (`every_column`, when the row itself
    is being sealed and nothing in it changed)."""
    state = sa_inspect(obj)
    closed = unopenable(obj) if every_column else set()
    for name in _SEALED_COLUMNS.get(type(obj), ()):
        if name in closed:
            continue
        value = state.dict.get(name) if not every_column else getattr(obj, name)
        marked = seal_mark(value)
        if marked is None:
            continue
        if not every_column and not state.attrs[name].history.has_changes() and state.has_identity:
            continue
        setattr(obj, name, marked)
        if every_column:
            flag_modified(obj, name)
    if every_column:
        for reading in _readings_of(obj):
            seal_row(reading, every_column=True)


def _readings_of(obj: object) -> list:
    """The page readings and binned readings of a file (`PageRead`, `BinnedReading`): sealed and unsealed with it."""
    session = object_session(obj)
    if session is None or not isinstance(obj, (Attachment, MediaUpload)) or obj.id is None:
        return []
    kind = "attachment" if isinstance(obj, Attachment) else "upload"
    with session.no_autoflush:
        return [row for model in (PageRead, BinnedReading) for row in session.scalars(select(model).where(model.kind == kind, model.source_id == obj.id))]


def unseal_row(obj: object) -> None:
    """Write `obj`'s sealed columns back as plain text (its owner was made
    ordinary): what is loaded is the plain text, so rewrite it as it is."""
    closed = unopenable(obj)
    for name in _SEALED_COLUMNS.get(type(obj), ()):
        if name in closed:
            continue
        value = getattr(obj, name)
        if isinstance(value, (str, list)):
            setattr(obj, name, list(value) if isinstance(value, list) else str(value))
            flag_modified(obj, name)
    for reading in _readings_of(obj):
        unseal_row(reading)


@event.listens_for(Session, "before_flush")
def _seal_private_writes(session, flush_context, instances):
    """Every write to a row whose owner is private goes in encrypted."""
    with session.no_autoflush:
        rows = [obj for obj in list(session.new) + list(session.dirty) if type(obj) in _SEALED_COLUMNS]
        private_spaces = _private_space_ids(session) if any(isinstance(obj, tuple(_SPACE_SEALED)) for obj in rows) else None
        boards: dict = {}
        for obj in rows:
            if _sealed_owner_private(session, obj, private_spaces, boards):
                seal_row(obj)


@event.listens_for(Session, "before_flush")
def _set_workspace(session, flush_context, instances):
    workspace_id = session.info.get("workspace_id")
    if workspace_id and workspace_id != "all":
        for obj in session.new:
            if isinstance(obj, WorkspaceMixin):
                # Ensure we don't overwrite if manually set elsewhere
                # A goal says which space it is in, "none" included (`repo/goals.create`).
                if isinstance(obj, Goal) and "workspace_id" in obj.__dict__:
                    continue
                if not obj.__dict__.get("workspace_id"):
                    obj.workspace_id = workspace_id


#: `session.info` key: notes and moved documents that joined a private space
#: in this transaction, sealed by `_seal_private_space_joins` before it lands.
_JOINED_PRIVATE = "joined_private_space"


def _joined_space(obj: object, new: bool) -> bool:
    if new:
        return True
    history = sa_inspect(obj).attrs["workspace_id"].history
    return history.has_changes()


@event.listens_for(Session, "before_flush")
def _note_private_space_joins(session, flush_context, instances):
    """INBOX 1727: whatever is made in, or moved into, a private space is
    sealed, by whichever route wrote it. A new document is sealed before its
    first write; a note (whose sealing is `set_private`, too much to run in
    a flush) and a moved document are sealed before the commit lands."""
    joined = [
        (obj, obj in session.new)
        for obj in list(session.new) + list(session.dirty)
        if isinstance(obj, (Entry, Document)) and (not obj.is_private or getattr(obj, "is_board", False))
    ]
    if not (joined := [(obj, new) for obj, new in joined if _joined_space(obj, new)]):
        return
    with session.no_autoflush:
        private = set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))
    for obj, new in joined:
        if (obj.workspace_id or "default") not in private:
            continue
        if isinstance(obj, Document) and new:
            obj.is_private = True
            obj.sealed_by_space = True
            seal_row(obj, every_column=True)
        else:
            session.info.setdefault(_JOINED_PRIVATE, []).append(obj)


#: Seals what joined a private space. entry/private_space.py sets it on import
#: (it imports the manager, which imports this module: a cycle the other way).
JOIN_SEALER: Callable[[Session, object], object] = lambda session, obj: None  # noqa: E731


@event.listens_for(Session, "before_commit")
def _seal_private_space_joins(session):
    pending = session.info.pop(_JOINED_PRIVATE, None)
    if not pending:
        return
    for obj in pending:
        JOIN_SEALER(session, obj)


@event.listens_for(Session, "after_soft_rollback")
def _forget_private_space_joins(session, previous_transaction):
    session.info.pop(_JOINED_PRIVATE, None)


class User(Base):
    """Single-user unlock. One row, bcrypt password hash."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class WebPage(Base):
    """A page fetched in a chat, kept on this computer for a week (CHAT_PLAN,
    the web-search store). Never sent anywhere; `search/webstore.py` owns it."""

    __tablename__ = "web_pages"

    id: Mapped[int] = mapped_column(primary_key=True)
    url_key: Mapped[str] = mapped_column(String(2000), unique=True, index=True)
    url: Mapped[str] = mapped_column(String(2000))
    title: Mapped[str] = mapped_column(String(500), default="")
    domain: Mapped[str] = mapped_column(String(255), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    links: Mapped[list | None] = mapped_column(JSON, default=None)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, index=True)


class Vault(Base):
    """The wrapped data key for private notes (one row).

    Only the *wrapped* key is stored. Unwrapping needs the password, so this
    row on its own reveals nothing, which is the whole point of keeping it
    next to the notes it protects.
    """

    __tablename__ = "vault"

    id: Mapped[int] = mapped_column(primary_key=True)
    kdf_salt: Mapped[bytes] = mapped_column(LargeBinary(32))
    wrapped_dek: Mapped[bytes] = mapped_column(LargeBinary(128))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: The same data key wrapped a second time, by the recovery key (INBOX
    #: 663; crypto.new_recovery_key). Null until one is made. The key itself
    #: is never stored: only its salt and what it wraps, so this row alone
    #: still reveals nothing. Replacing the key, using it, or re-keying the
    #: vault rewrites all three, which is what makes an old key dead.
    recovery_salt: Mapped[bytes | None] = mapped_column(LargeBinary(32), default=None)
    recovery_wrapped_dek: Mapped[bytes | None] = mapped_column(LargeBinary(128), default=None)
    recovery_created_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: When every saved answer was looked through for private words (`entry/private_answers.sweep`). A vault made
    #: before that was done has none (the auto-migrator adds the column empty), and the next unlock does it.
    answers_checked_at: Mapped[datetime | None] = mapped_column(DateTime, default=stamp)


#: Where notes land when no AI is available or it cannot decide: the lack of a filing, kept as a category's name.
UNCATEGORISED = "Uncategorised"


class Category(Base, WorkspaceMixin):
    """A filing category. **Unique per space, not globally.**

    The `unique=True` this used to carry on `name` alone predates spaces, and
    it made two spaces genuinely unable to coexist: the moment a note in one
    space needed a category another space already had, "Uni", "Work",
    "Ideas", every ordinary name: `get_or_create_category` looked it up
    under the *current* space's filter, found nothing, inserted, and hit a
    global UNIQUE. Reproduced as a **500 on `POST /entries`**: creating a
    note in a second space simply failed, which is as close to "spaces do not
    work" as a bug gets.

    Two categories with the same name in two spaces are two different
    categories, that is the entire point of a space, so the constraint
    moves to the pair. Within one space the old guarantee is unchanged.
    """

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("workspace_id", "name", name="uq_categories_workspace_name"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = readable_name(100)  # sealed in a private space, with the description (L-general-4760)
    description: Mapped[str | None] = mapped_column(SealedText, default=None)
    #: The colour the person chose for this category (INBOX 441 (4)): a palette
    #: key the swatch picker offers ("teal") or a `#rrggbb` hex, validated in
    #: `routes_categories.py`. NULL is "automatic": every surface then draws
    #: the colour it always did. Kept on the row, not in preferences, so a
    #: rename keeps it, a merge keeps the target's and a delete drops it with
    #: no clean-up pass.
    colour: Mapped[str | None] = mapped_column(String(16), default=None)
    #: Its icon (L-ui-modernisation-1379): one emoji, or `ph-` and a Phosphor
    #: name, validated in `routes_categories.py`, or `dot` when the person asked
    #: for the colour dot. NULL leaves it to `auto_icon`.
    icon: Mapped[str | None] = mapped_column(String(40), default=None)
    #: The app's own choice, kept so it never moves (`entry/category_icons.py`
    #: names its states). Drawn only while `icon` is NULL.
    auto_icon: Mapped[str | None] = mapped_column(String(40), default=None)
    #: Its place on the ring of automatic colours, kept from when it is first listed so others coming and going never move it.
    colour_place: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class EntryCategory(Base):
    """A note's further categories (L-world-class-173): `entries.category_id`
    stays the one the filer decides; a row here is a second place the person
    put the note. Only people write it, so the janitor's single centroid rule
    is untouched. Both keys cascade, so deleting a note or a category needs no
    clean-up pass; a row naming the note's own primary category is never read
    (`entry/memberships.py`)."""

    __tablename__ = "entry_categories"

    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class NoteGroup(Base, WorkspaceMixin):
    """A set of notes a person gathered by hand (L-world-class-172), apart from
    categories and tags: no model files into it and no rule re-sorts it."""

    __tablename__ = "note_groups"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_note_groups_workspace_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = readable_name(100)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class NoteGroupMember(Base):
    __tablename__ = "note_group_members"

    group_id: Mapped[int] = mapped_column(ForeignKey("note_groups.id", ondelete="CASCADE"), primary_key=True)
    entry_id: Mapped[int] = mapped_column(
        ForeignKey("entries.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Entry(Base, WorkspaceMixin, PermanentIds):
    __tablename__ = "entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[str] = mapped_column(Text)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id"), default=None
    )
    # JSON string array, e.g. '["joke", "dad"]' (plan §5).
    tags: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    # 0–100. How sure the AI was when it filed this (0 = no AI involved).
    ai_confidence: Mapped[int] = mapped_column(Integer, default=0)
    #: Tags offered when the note was filed, kept for the person to take or
    #: discard (INBOX 440), and the ones they discarded, never offered again.
    #: JSON string arrays like `tags`; additive, so old rows backfill to [].
    suggested_tags: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    discarded_tags: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    #: "Don't suggest tags for this note" (brief 89): no suggestion is made,
    #: kept or shown while it is set, and what was kept comes back when it is
    #: cleared. Additive scalar, so old rows backfill to false.
    tag_suggest_off: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Where this note is in the filing queue: `done` (the only state a note
    #: filed synchronously is ever in), `pending` (saved, category not
    #: decided yet), or `failed` (the background pass raised and gave up, 
    #: the note keeps whatever category it was created with).
    #:
    #: This exists because filing used to be part of *saving*. `POST
    #: /entries` ran `janitor.categorise` inline, which asks a local model,
    #: so the composer sat disabled behind a spinner for as long as that
    #: took: reported as "the making of new notes was slow and annoying...
    #: I feel like the note panels should disappear while filing and
    #: continuing in the backend". A scalar string default so the additive
    #: auto-migrator backfills every existing row to `done`, which is
    #: exactly right: every note written before this column existed was
    #: filed before its POST returned.
    filing_state: Mapped[str] = mapped_column(String(10), default="done")
    #: The note this one turned out to be a near-duplicate of, found by the
    #: same background pass that files it. Only ever set on a background-filed save:
    #: a synchronous one returns its `similar` in the create response. NULL (most notes) is "no duplicate, or not
    #: looked for yet": not worth telling apart, as both lead to the same UI.
    #:
    #: Not a ForeignKey on purpose: the note it points at can be deleted,
    #: and an advisory pointer going stale must never take a `DELETE` down
    #: with it. `filing_status` resolves it and shrugs when it is gone.
    filing_similar_id: Mapped[int | None] = mapped_column(Integer, default=None)
    #: The model's proposed new category (L-general-600), kept for the chip; "" is none.
    filing_proposal: Mapped[str] = mapped_column(SealedTitle(80), default="", server_default="")
    #: Filing's title and related notes for the card, JSON (`entry/filing_offer.py`, L-general-604); "" is none.
    filing_offer: Mapped[str] = mapped_column(SealedText(), default="", server_default="")
    # Bumped every time this entry is opened or returned by a chat
    # question: feeds the "most used" dashboard.
    access_count: Mapped[int] = mapped_column(Integer, default=0)
    #: **When it was last opened, as opposed to how often.** Reported: "the
    #: opens a note you opened or edited most recently button doesnt update
    #: and just shows my latest note". The dashboard's Continue pill promises
    #: "opened or edited" and could only deliver "edited", because a count
    #: says how many times without saying when, and `updated_at` moves only
    #: when the text changes. Reading an old note is coming back to it, and
    #: that is exactly the case the pill was useless in.
    #:
    #: Null on every row that existed before this column did (the auto-
    #: migrator cannot run `utcnow` in DDL, see this module's own note), which
    #: is the right answer rather than a missing one: an entry nobody has
    #: opened *since the app learned to remember* has no opening to report,
    #: and every reader below falls back to `updated_at` for it.
    last_opened_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: **When a person last changed what the note says**: its text (and so
    #: its title), its tags or its category. Not `updated_at`, which has
    #: `onupdate=stamp` and so moves when the note is merely opened (the
    #: open bumps `access_count`) or filed by the AI: a list sorted by that
    #: reorders itself on every click. Set by `manager.mark_edited` at each
    #: per-note edit path and nowhere else; never on view, filing, pinning,
    #: a privacy toggle or a notebook-wide tag or category rename. Null on
    #: a note never edited since it was written (and on every row older than
    #: the column), so a reader sorts by `edited_at` falling back to
    #: `created_at`. This module's UTC `DateTime`, not the plain one: the
    #: plain type reads back naive, so the PUT response and a later GET
    #: disagreed by the "Z" (measured while writing its test).
    edited_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: The offline queue's own name for the save that made this note
    #: (`EntryCreate.client_key`), so a resend whose answer was lost is the
    #: same note, after a restart too, and two resends at once cannot both
    #: create: unique where set (`_UNIQUE_INDEXES`). Audit 2026-10-05,
    #: ARCH-23; INBOX 434 named the restart half.
    client_key: Mapped[str | None] = mapped_column(String(80), default=None)
    # Train-of-thought threads: a child continues its parent.
    # (Added by the auto-migrator as a plain column on old DBs, the FK
    # constraint only exists on freshly created databases.)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("entries.id"), default=None
    )
    # Pinned entries float to the top of lists and the dashboard.
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Kept in every chat and agent turn until unpinned (L-chat-846), read by `api/chat_pinned.py`; not `pinned` (Favourites).
    pinned_context: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    #: The colour a person gave this note (INBOX 1479): a swatch key such as
    #: "teal" (`schemas.NOTE_COLOURS`), never a hex, so the theme picks the
    #: shade. Null is no colour. Additive scalar: old rows read as null.
    colour: Mapped[str | None] = mapped_column(String(16), default=None)
    # True when the USER chose the category (guided mode or a manual
    # move): the janitor then keeps its hands off during re-filing.
    user_filed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=stamp, onupdate=stamp
    )
    # Soft delete = recycle bin (adds restore/auto-clear).
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    # Archive = kept, but out of the way, a third state, distinct from the
    # recycle bin: archiving never counts as deleting, so it's excluded from
    # normal listings the same way a binned note is, but nothing about it is
    # bound for auto-clear or purge. Null means "not archived"; the timestamp
    # itself (not a separate boolean) is the flag, same pattern as
    # deleted_at above (BACKLOG §4 item 3 / §26, ROADMAP Tier 3 §30b).
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    # Private notes have their content encrypted at rest. Scalar default so
    # the additive auto-migrator backfills every existing row as not-private.
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Sealed because it joined a private space, not by its own switch: "Make
    #: it ordinary" on the way out unseals only these (INBOX 1727).
    sealed_by_space: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: The category this binned note was in when an import's Undo removed it; restore makes it again (`manager.restore_entry`).
    binned_category: Mapped[str | None] = mapped_column(SealedTitle(100), default=None)
    binned_place: Mapped[int | None] = mapped_column(Integer, default=None)  # and its colour's place
    # ROADMAP.md item 34. Null means "never scanned"; set (even with zero
    # entities found) after a pass, so a note that genuinely mentions none
    # isn't rescanned by every autonomous pass forever. A plain timestamp
    # rather than a boolean so a future re-scan policy ("older than 30
    # days") has something to compare against without a second column.
    entities_extracted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    # A note captured quickly, from a text-selection popup, say, and not
    # yet looked at properly. Shown normally everywhere (unlike is_private,
    # this changes nothing about how the note reads or where it appears),
    # just flagged, so nothing captured on the fly gets lost in the list
    # before its author comes back to it. Scalar default so the additive
    # auto-migrator backfills every existing row as not-a-draft.
    is_draft: Mapped[bool] = mapped_column(Boolean, default=False)
    # Where a clipped web-reader highlight came from (BACKLOG §65's
    # "reader-mode capture", the Kortex/Eden read's item 6). Real metadata
    # now, not just a link folded into `content`: `saveSelectionAsNote`
    # (app.js) still writes the same markdown blockquote-plus-link into the
    # body too: a note is fundamentally plain markdown and must stay
    # readable/exportable with no app behind it, but a queryable column is
    # what lets a note card show a real "from the web" badge, or a future
    # "show me everything I clipped from this site" filter, without parsing
    # markdown to find out. Null means "not a clipping", same convention as
    # every other optional column here.
    source_url: Mapped[str | None] = mapped_column(SealedTitle(2000), default=None)
    source_title: Mapped[str | None] = mapped_column(SealedTitle(300), default=None)
    # A note that has ever been used as a whiteboard, created as one via
    # "+ New board", or drawn on directly (routes_whiteboard.py's own
    # "a board is just a note" design). Reported live: a board vanished from
    # the "Switch board" list the moment its last card/sketch/object was
    # removed, which read exactly like the board itself had been deleted, 
    # it hadn't; list_boards() only ever listed notes with a *current*
    # nonzero node/sketch/object count, so a freshly created empty board, or
    # one cleared back to empty mid-edit, dropped out of the only UI that
    # could find it again. Scalar default so the additive auto-migrator
    # backfills every existing row as not-a-board; an already-drawn-on note
    # stays visible regardless (its counts are still nonzero), so nothing
    # already in someone's board list disappears from this change.
    is_board: Mapped[bool] = mapped_column(Boolean, default=False)
    #: A note made by a map gesture: a concept map's root, or a card that Tab
    #: or Enter added on a board (audit 2026-10-05, UX-06). It is a real note
    #: (the card reads its text from it, search and Ask find it), but a map of
    #: forty topics used to put forty one-word rows at the top of Notes and in
    #: Recently added. Those two lists leave it out; nothing else changes.
    #: Scalar default so the additive auto-migrator backfills every existing
    #: row as an ordinary note; the Alembic step marks the old ones.
    map_topic: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Board-level settings, as a small JSON object, for a note being used as
    #: a board: `{"type": "board"|"map", "layout": "free"|"tree-right"|
    #: "tree-left"|"tree-both"|"tree-down"|"radial"|"logic-right"|"timeline"|"fishbone"|"tree-table"}`.
    #: NULL: the overwhelmingly common case, since
    #: almost no note is a board, means "every default", never "unknown", so
    #: the auto-migrator's own NULL backfill leaves every existing board
    #: reading exactly as it did before this column existed: a free-layout
    #: whiteboard.
    #:
    #: **One JSON column rather than a column per setting**, and rather than a
    #: `board_settings` table (MINDMAP_PLAN.md §4, option B: "a `type` and a
    #: `layout` on the existing board entry"). `entries` is the notebook's
    #: widest and busiest table, and board-level settings are a family that
    #: keeps growing, type, layout, a default node colour, tidy-on-drop , 
    #: none of which any *note* has any use for. Two more booleans on every
    #: row of `entries` to describe the handful of rows that are boards is the
    #: wrong shape; a table with one row per board, joined on every list, is
    #: the wrong shape in the other direction. `WhiteboardObject.kind` is this
    #: file's own precedent for not adding structure per idea.
    #:
    #: Nothing queries *inside* it in SQL: `list_boards` already materialises
    #: every board to build its preview, so the `?type=map` filter reads this
    #: in Python over a list that is tens of rows long, not thousands.
    board_settings: Mapped[str | None] = mapped_column(SealedText(locked=""), default=None)

    @property
    def board_kind(self) -> str | None:
        """"board" or "map" for a board (a mind map is a board whose settings
        say `type: "map"`, MINDMAP_PLAN section 4), None for a note. Sent on
        every entry (`EntryOut.board_kind`), so a list that is handed a board
        can draw and open it as one (the owner, 2026-10-10: "a whitebaord
        showed as a note in the notes ask subtab matching records column").
        Settings that do not parse mean a plain board, as
        `routes_whiteboard._board_settings` reads them."""
        if not self.is_board:
            return None
        try:
            parsed = json.loads(self.board_settings or "{}")
        except (TypeError, ValueError):
            parsed = {}
        return "map" if isinstance(parsed, dict) and parsed.get("type") == "map" else "board"
    #: Where this note came from in an imported vault, a **relative** path
    #: like `Projects/Roadmap.md`, empty for everything written in this app.
    #:
    #: Asked for directly: *"kortex and obsidian files and md file trees and
    #: being able to link notes and obsidian md files and stuff is I think the
    #: largest gap that is missing right now."* The importer already read a
    #: whole vault, and threw its shape away: every file landed as a flat note
    #: with the folders gone and the **filename gone with them**. That second
    #: loss is the one that matters, because Obsidian's `[[wiki links]] name
    #: the file*, so a vault imported here arrived with every internal link
    #: pointing at nothing.
    #:
    #: A relative path, never an absolute one: it is a *structure*, not a
    #: location on the machine that happened to do the import, and storing
    #: someone's home directory in a notebook that syncs nowhere is a leak
    #: with no upside. A scalar `""` default so the additive auto-migrator
    #: backfills existing rows: "written here", which is what they all are.
    source_path: Mapped[str] = mapped_column(String(500), default="")
    #: The document a note was extracted from (`/extract/commit`), for the
    #: provenance chip (L-general-42). Not `source_path`: that marks the text as
    #: outside for the injection guard, and the person's own document is not.
    #: Nullable and additive, a plain integer so a deleted document leaves the
    #: note intact (the chip then says "a document").
    origin_document_id: Mapped[int | None] = mapped_column(default=None)
    # ROADMAP §87.1: a node held in place with a double-click on the Graph tab (`d.fx`/`d.fy`)
    # lived only on the in-memory D3 node, gone when `/graph` was refetched. Both null or both
    # set (`routes_graph.py`'s setter enforces it). Distinct from `pinned` (floats in lists)
    # and `pinned_context` (kept in chat): "hold still at this point on the map".
    graph_pin_x: Mapped[float | None] = mapped_column(Float, default=None)
    graph_pin_y: Mapped[float | None] = mapped_column(Float, default=None)


class Entity(Base):
    """A person/project/thing worth naming, independent of any one note.

    ROADMAP.md item 34: every edge in the graph used to connect two whole
    notes; a name mentioned in passing across a dozen notes was a dozen
    separate matches, not one thing with a dozen mentions. Deliberately
    smaller than a full ontology, no entity-to-entity graph, no type
    system beyond the free-text `name` a local model already extracted.
    Membership (`EntityMention`) is the only edge kind, on purpose (see
    `ai/entities.py`).
    """

    __tablename__ = "entities"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Not unique at the DB level: two different models/passes proposing
    # "Sarah" for two actually-different Sarahs is a real ambiguity this
    # MVP doesn't try to resolve, matching the roadmap item's own explicit
    # scope cut. `entities.py` still merges exact, case-folded name matches
    # within one pass so the same note doesn't create the same entity twice.
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: GRAPH_PLAN KG5: person, place, project, organisation or thing
    #: (`ENTITY_KINDS`); null where nothing said, which every entity found
    #: before this column existed is.
    kind: Mapped[str | None] = mapped_column(String(16), default=None)
    #: Other names for the same thing, a JSON list of strings: a merged
    #: entity's name lands here, so extraction finding it again lands on the
    #: survivor rather than making the duplicate a second time.
    aliases: Mapped[list | None] = mapped_column(JSON(none_as_null=True), default=None)
    #: Set on the entity a merge emptied: its mentions moved to this id. The
    #: row stays so an old name resolves; nothing lists it (it has no mentions).
    merged_into: Mapped[int | None] = mapped_column(Integer, default=None)
    #: WORLD_CLASS_PLAN B4's stamp: the model that first found the name, with
    #: `created_at` the when. Null on every entity from before the column,
    #: whose finder was never kept; the page then says only when.
    model: Mapped[str | None] = mapped_column(String(80), default=None)
    #: The contact that made this person, and where each other name came from (`entry/name_sources.py`); null is "not known".
    made_by: Mapped[int | None] = mapped_column(Integer, default=None)
    names_from: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), default=None)


#: The kinds an entity can be (GRAPH_PLAN KG5). Closed, like LINK_TYPES: the
#: graph colours by it and the extraction prompt has to choose one.
ENTITY_KINDS = ("person", "place", "project", "organisation", "thing")


class EntityMention(Base):
    """One note mentioning one entity, membership, not a graph edge kind."""

    __tablename__ = "entity_mentions"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: Who found it: a model, a name kept by hand or an "@" (`entry/name_sources.py`); null is "not known".
    found_by: Mapped[str | None] = mapped_column(String(8), default=None)


class LinkProps(TypeDecorator):
    """`entry_links.props`: a JSON object, or a JSON string of ciphertext on a
    link touching a private note, read back as the object while the vault is
    open and as `None` while it is locked.

    Props are short values a person wrote about the two notes, so they get
    `LinkReason`'s treatment (sweep 1004; GRAPH_PLAN KG decisions). The same
    division of labour: `manager` decides what to seal and writes the stored
    form, this type only reads it, so every reader of `link.props` is
    unchanged. The sealed form is the encrypted `json.dumps` of the object,
    stored as a JSON string, which a plain object can never be mistaken for.
    """

    impl = JSON
    cache_ok = True

    def __init__(self):
        super().__init__(none_as_null=True)

    def process_result_value(self, value, dialect):
        if not isinstance(value, str):
            return value
        from tessellate.core import crypto

        if not crypto.is_encrypted(value):
            return value
        key = LinkReason.key_source()
        if key is None:
            return None
        try:
            parsed = json.loads(crypto.decrypt(key, value))
        except (crypto.DecryptionError, ValueError):
            return None
        return parsed if isinstance(parsed, dict) else None


#: The columns whose change is a person editing a board or mind map. Anything
#: else written to a board's `Entry` row (opening it bumps `access_count` and
#: `last_opened_at`; the librarian stamps `filing_state`; a reindex or
#: embedding pass touches bookkeeping) is the app's own and must not move the
#: time the Library shows. Reported 2026-10-10: "idk why it says just now on
#: the mindmap when I hadnt been on it". `Entry.updated_at` has
#: `onupdate=stamp`, so *any* UPDATE moved it. A note keeps its time for the
#: reading columns alone (sync: an opened copy beat a later edit made elsewhere).
_BOARD_EDIT_COLUMNS = frozenset(
    {"content", "board_settings", "tags", "category_id", "is_deleted", "deleted_at", "archived_at"}
)
_READING_COLUMNS = frozenset({"access_count", "last_opened_at", "entities_extracted_at"})


@event.listens_for(Entry, "before_update")
def _only_an_edit_moves_the_time(mapper, connection, target):  # noqa: ANN001
    state = sa_inspect(target)
    changed = {attr.key for attr in state.attrs if attr.history.has_changes()}
    if not (changed.isdisjoint(_BOARD_EDIT_COLUMNS) if target.is_board else changed <= _READING_COLUMNS):
        return
    if not changed or "updated_at" in changed:
        return
    held = state.dict.get("updated_at")
    if held is None:
        return
    # Naming the column in the UPDATE's SET list is what stops `onupdate`
    # firing; setting it to its own value is not a change, so flag it.
    flag_modified(target, "updated_at")


class EntryLink(Base, WorkspaceMixin):
    """A user- or AI-made connection between two entries."""

    __tablename__ = "entry_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"))
    target_entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    # Optional, free text: "why are these connected?" A shared tag or a
    # reply thread says why on its own; a manual or AI-made link often
    # doesn't ("a note about uni and gym might still be related if they're
    # both about scheduling", user-reported). Nullable rather than an empty
    # string default so "no reason given" and "reason is blank" aren't the
    # same row on old links backfilled by the auto-migrator.
    reason: Mapped[str | None] = mapped_column(LinkReason, default=None)
    # How sure `create_link` was of a reason it deduced itself, 0..1, set
    # only when the reason above came from embedding similarity rather than
    # from a person or the AI saying it in words. A human- or model-given
    # reason is taken at face value and leaves this null; null also means
    # "nothing could be deduced", which is deliberately indistinguishable
    # from "nobody tried", both display as no reason at all.
    reason_confidence: Mapped[float | None] = mapped_column(Float, default=None)
    # What *kind* of connection this is, from LINK_TYPES below, or null,
    # which is what every link created before this column existed carries and
    # means exactly what a link has always meant: "these are related".
    #
    # Nullable and additive on purpose: the auto-migrator can ADD COLUMN and
    # nothing else (see this module's own header), so a default of null is the
    # only shape that leaves an existing notebook's links valid and unchanged.
    #
    # A closed vocabulary rather than free text, because three things read it, 
    # the graph styles edges by it, the traversal weights them by it, and the
    # model has to choose one, and none of those can do their job against an
    # open set of synonyms. The free-text half of "why" already exists and is
    # `reason` above; this is the part that has to be machine-readable.
    link_type: Mapped[str | None] = mapped_column(String(24), default=None)
    #: Where the link came from (GRAPH_PLAN 518): "wiki" when a `[[name]]` in
    #: the source's text made it, so taking the name out takes the link away;
    #: null for a link a person or Atlas made, which only they remove.
    #: `link_type` is the meaning and must not carry this.
    origin: Mapped[str | None] = mapped_column(String(8), default=None)
    #: INBOX 693, the owner: "what if the user makes a link meaning for the
    #: note link to be omnidirectional and not a directional link??" True: the
    #: link runs both ways and the graph draws no arrow on it; False: one way,
    #: source to target. Null, every link made before this column, defers to
    #: its type's own `directed` (a typed link with no inverse reads both
    #: ways) and, untyped, to one way, which is what an arrow has always said.
    two_way: Mapped[bool | None] = mapped_column(Boolean, default=None)
    #: GRAPH_PLAN KG3: properties on the link itself (a JSON object of short
    #: scalar values: "count": 4, "since": "2026"), null for none.
    props: Mapped[dict | None] = mapped_column(LinkProps(), default=None)


class RelationType(Base):
    """A kind of link a person added (GRAPH_PLAN KG3): "Part of" with its
    inverse "Has part". The seven built-ins (`LINK_TYPES`) stay in code, so a
    notebook with none of these rows behaves exactly as before; `key` is what
    `EntryLink.link_type` stores."""

    __tablename__ = "relation_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    #: What the link is called from its other end; null means the same name.
    inverse: Mapped[str | None] = mapped_column(String(60), default=None)
    directed: Mapped[bool] = mapped_column(Boolean, default=True)
    colour: Mapped[str | None] = mapped_column(String(16), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class EntryProperty(Base):
    """One value of one property of one note (GRAPH_PLAN KG4): an index of
    the `---` block at the top of the note's text, which is the truth, rebuilt
    on every save (`manager.reindex_properties`). A list property is a row per
    value. `number` and `date` are the value read as one, when it reads, so a
    query can compare them; a private note has no rows at all."""

    __tablename__ = "entry_properties"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    key: Mapped[str] = mapped_column(String(60), index=True)
    value: Mapped[str] = mapped_column(String(300), default="")
    number: Mapped[float | None] = mapped_column(Float, default=None)
    date: Mapped[datetime | None] = mapped_column(DateTime, default=None)


#: What a note type's field can hold (KG4): the shape a value is read as and
#: the control the property table draws for it.
NOTE_FIELD_KINDS = ("text", "number", "date", "note", "list", "checkbox")


class NoteType(Base):
    """A kind of note with its own fields (KG4): "Meeting" with attendees and
    a date. A note is of a type when its properties say `type: Meeting`; a
    new note of a type starts with the type's fields in its block."""

    __tablename__ = "note_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    icon: Mapped[str | None] = mapped_column(String(30), default=None)
    colour: Mapped[str | None] = mapped_column(String(16), default=None)
    #: `[{"name": ..., "kind": one of NOTE_FIELD_KINDS}]`, in order.
    fields: Mapped[list | None] = mapped_column(JSON(none_as_null=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


#: The kinds of connection a link can carry, and what each one means.
#:
#: `contradicts` is the one worth having built this for: a notebook that can
#: show you where you disagreed with yourself is not something an embedding
#: similarity score can ever produce, however well tuned.
LINK_TYPES: dict[str, str] = {
    "related": "Related: these belong together",
    "continues": "Continues: this carries on from that",
    "context": "Extra context: this explains or supports that",
    "supports": "Supports: this is evidence for that",
    "contradicts": "Contradicts: these disagree",
    "example_of": "Example of: this is an instance of that",
    #: INBOX 1842 (L163 O11): this note replaces that one; the older one reads
    #: "Superseded by" with a link to the newer (the inverse below).
    "supersedes": "Supersedes: this replaces that",
}

#: Each built-in's name from its other end (GRAPH_PLAN KG3), and whether it
#: has a direction at all: "related" and "contradicts" read the same both ways.
LINK_TYPE_INVERSES: dict[str, str | None] = {
    "related": None,
    "continues": "Continued by",
    "context": "Explained by",
    "supports": "Supported by",
    "contradicts": None,
    "example_of": "Has example",
    "supersedes": "Superseded by",
}

# ROADMAP §87.5's first slice, using only what a link already stores, no new
# column, no migration. A named type is a considered choice (a person or the
# AI, with approval) and reads as a stronger connection than a bare link,
# which is why every one of the six above gets the same boost regardless of
# which: the distinction that matters here is "somebody decided this" versus
# "nobody said", not a ranking between "supports" and "contradicts", those
# are equally deliberate.
TYPED_LINK_BOOST = 1.5

# A floor, not a zero: `reason_confidence` only exists on a reason nobody
# actually gave (see the column's own docstring): it is a guess, and a
# low-confidence guess should weigh less, but even a 10%-confidence deduction
# is still a real signal, not nothing.
DEDUCED_LINK_FLOOR = 0.5


def link_strength(link_type: str | None, reason_confidence: float | None) -> float:
    """One number for how strong an `EntryLink` is. 1.0 is the baseline, a
    bare link with no type and no deduced-reason confidence, which is what
    every link created before either column existed still is.

    Consumed by `entry/paths.py`'s shortest-path weighting (as a divisor: 
    strength up, cost down) and `search_manager.graph_expansion()`'s
    neighbour ordering (as a sort key, strength up, ranked first), so a
    typed or well-evidenced connection is preferred over a bare one in both
    the places that already claimed to do this and did not.

    Deliberately **not** the full composite §87.5 scopes (shared tags,
    category, temporal proximity): those are derived signals that would
    need computing per-pair at query time on two hot paths (every chat/ask
    retrieval goes through `graph_expansion`), and neither has been measured
    against real usage yet. This uses only what a link already carries.
    """
    strength = TYPED_LINK_BOOST if link_type else 1.0
    if reason_confidence is not None:
        strength *= max(DEDUCED_LINK_FLOOR, reason_confidence)
    return strength


class EmbeddingRecord(Base):
    """One vector per entry, stored as raw float32 bytes, never pickle
    (plan §4). model_version + dim let us detect stale vectors after an
    embedding-backend switch (plan §6.5)."""

    __tablename__ = "embeddings"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), unique=True)
    embedding: Mapped[bytes] = mapped_column(PackedVector())
    dim: Mapped[int] = mapped_column(Integer)
    model_version: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class ChunkVector(Base):
    """One vector per paragraph of a long note (WORLD_CLASS_PLAN §14 item 3,
    row 6).

    One vector per note loses a long note: a paragraph about the boiler in a
    page about the house is a twentieth of the note's vector, and a question
    about the boiler scores the whole page as barely related. A note of two
    or more paragraphs (`embeddings.paragraph_chunks`) gets a row per
    paragraph here as well; a short note has none, since its one paragraph is
    the note and its vector already exists.

    **`embedding_id` is the note vector these rows were cut beside.** Ten
    places delete a note's `EmbeddingRecord` (purge, private, re-embed, the
    category re-embed, restore), mostly with bulk statements no hook sees.
    Rather than teach every one of them about this table, a chunk only counts
    while the note's live vector is the one it was stored with
    (`search/chunks.py`): a deleted or replaced note vector retires its
    chunks at once, whoever deleted it. `store_for_entry` and the orphan pass
    remove the rows themselves.

    **No foreign key on `entry_id`, on purpose.** Foreign keys are enforced
    here, and the entry hard-delete paths (purge, the bin, a workspace delete)
    each list the side tables they clear first; a key here would make every
    one of them fail until it learned this table's name. A row whose note is
    gone is already inert by the `embedding_id` rule, and
    `clean_orphaned_vectors` deletes it. `set_private` deletes them at once,
    because a vector derived from the text is what the encryption hides.

    `start`/`end` are offsets into the note's content as it was embedded, the
    paragraph anchor a grounded sentence points at. `digest` lets a re-save
    reuse the vectors of the paragraphs that did not change, so editing one
    paragraph of a long note embeds one paragraph.
    """

    __tablename__ = "chunk_vectors"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(Integer, index=True)
    embedding_id: Mapped[int] = mapped_column(Integer)
    ordinal: Mapped[int] = mapped_column(Integer)
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int] = mapped_column(Integer)
    digest: Mapped[str] = mapped_column(String(32))
    embedding: Mapped[bytes] = mapped_column(PackedVector())
    dim: Mapped[int] = mapped_column(Integer)
    model_version: Mapped[str] = mapped_column(String(200))


class StagedEmbedding(Base):
    """A note's vector from the model a switch is moving to (INBOX 700).

    Changing the embedding model used to delete each note's vector as the
    re-index reached it, so search fell back to keywords for the length of
    the pass. The new set is built here instead, beside the live one, and
    swapped in whole in one transaction when it is complete
    (`core/embedswitch.py`); until then every search reads `embeddings` on
    the old model. `model_version` names the target, so a resumed switch
    keeps what it already did and a switch to another model starts clean.

    No foreign key on `entry_id`, for `ChunkVector`'s reason: the hard-delete
    paths list the side tables they clear, and a row whose note is gone is
    dropped at the swap. A new table, so `create_all` builds it: no
    migration, the same as `job_runs`.
    """

    __tablename__ = "embeddings_staged"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(Integer, unique=True)
    embedding: Mapped[bytes] = mapped_column(PackedVector())
    dim: Mapped[int] = mapped_column(Integer)
    model_version: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class Attachment(PhotoMarks, Filed, Base, WorkspaceMixin, PermanentIds):
    """A file the user attached to an entry. The bytes live in
    the uploads/ folder under a random stored_name; the original
    filename is kept for downloads."""

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"))
    #: Sealed with its private note: a name says what the file is about (`biopsy.pdf`).
    filename: Mapped[str] = mapped_column(SealedTitle(255, locked="A private file"))
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    mime: Mapped[str] = mapped_column(String(100), default="application/octet-stream")
    size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: What this file *says*, so the AI and the Library can both read it.
    #:
    #: Asked for directly: "the files tab needs vision model and ocr model
    #: caption and text extraction. especially for documents containing
    #: diagrams, images, data or scanned pdfs… the text and analysis needs to
    #: be accessible to the ai models and modifyable by the user."
    #:
    #: `MediaUpload` has carried these four since captioning existed; an
    #: `Attachment`, which is what a file dropped onto a *note* actually is
    #:, carried none of them, so a scanned PDF attached to a note was, to
    #: this app, a filename and some bytes. Same columns, same never-
    #: distinguished NULL convention ("not run yet, or found nothing"), and
    #: the same "a person may overwrite any of it" rule; added by the
    #: additive auto-migrator on existing databases like every other
    #: backfilled column here.
    caption: Mapped[str | None] = mapped_column(SealedText(), default=None)
    caption_model: Mapped[str | None] = mapped_column(String(200), default=None)
    caption_edited: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Local Tesseract text for an image, or the extracted/converted text of
    #: a document (`core/docview.py`), one column either way, because what
    #: a reader wants is "the text in this file", not which extractor found it.
    ocr_text: Mapped[str | None] = mapped_column(SealedText(), default=None)
    #: A vision model reading the pages, for the case Tesseract cannot serve:
    #: handwriting, low contrast, a diagram whose meaning is in its layout.
    vision_ocr_text: Mapped[str | None] = mapped_column(SealedText(), default=None)
    vision_ocr_model: Mapped[str | None] = mapped_column(String(200), default=None)
    #: When a person last wrote or cleared its text (either reading, or a page's) by hand: their work, which an Undo keeps.
    text_set_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


class Conversation(Base, WorkspaceMixin, PermanentIds):
    """A saved chat. Turns are a JSON list of
    {"role": "user"|"assistant", "content": str, "thinking": str|None}
    - one blob per conversation is the boring right size for a
    single-user app.

    Was missing WorkspaceMixin entirely, reported directly: the Library
    showed every chat regardless of which space was active, while notes and
    documents (which do carry it) correctly scoped to zero. Chat history is
    named explicitly as space-specific in the spaces design notes; this was
    the one model that shipped without the mixin the feature depends on.
    Existing rows get `workspace_id="default"` from the additive
    auto-migrator's column default, same as every other backfilled column
    on this table."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    #: Sealed in a private space (INBOX 1727): a chat opened inside one reads its notes.
    title: Mapped[str] = mapped_column(SealedTitle(120, locked="Private chat"))
    messages: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    #: The title, sealed, while it quotes something private and `title` holds a stand-in (`entry/private_answers.py`).
    sealed_title: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Pinned chats sort above the rest. The list is flat and grows forever,
    # so the thread you keep coming back to sinks under a week of one-offs.
    # (Added by the auto-migrator on existing databases, defaulting to false.)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    #: A named group the chat sits in ("Trips"), blank for none (L-world-class-180): the
    #: sidebar's Group by folder, and the agent's `edit_chats`. Added by the auto-migrator.
    folder: Mapped[str] = mapped_column(SealedTitle(60), default="")
    # Kept, but out of the way, same shape as Entry.archived_at (BACKLOG
    # §30b), extended here to chats as that item's own named remaining
    # scope. Never implies deletion; added by the auto-migrator, defaulting
    # to NULL (not archived) on every existing row.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: Parent chat and last turn kept (L-chat-1654). No foreign key: a deleted parent
    #: leaves its forks a tree of their own; its Undo, same id, rejoins them.
    forked_from_id: Mapped[int | None] = mapped_column(Integer, default=None)
    forked_at_turn: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=stamp, onupdate=stamp
    )


class AskTurn(Base, WorkspaceMixin):
    """One question asked in the Ask box (Notes tab), with its answer and
    which notes answered it, durable so the box can be browsed back through
    like the notes it's about, not just re-asked from a five-item chip row.

    Deliberately not a Conversation: the Ask box is single-shot, notes-only
    Q&A (§35A) with no reply thread, so a flat row per question beats a
    JSON message list a saved chat needs. `raw_result_ids` records which
    notes answered it at the time, resolved back to live entries on read
    (routes_ask_history.py), so an edited or deleted note since then shows
    as it is now, or drops out cleanly rather than serving a stale copy.
    """

    __tablename__ = "ask_turns"

    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str] = mapped_column(SealedText(locked="A private question"))
    answer: Mapped[str] = mapped_column(SealedText())
    raw_result_ids: Mapped[str] = mapped_column(Text, default="[]")
    search_mode: Mapped[str] = mapped_column(String(40), default="")
    when_phrase: Mapped[str] = mapped_column(SealedTitle(120), default="")
    # Same provenance the live Ask box shows as a badge on each result
    # (similarity score, matched keyword(s), or "linked to a match"), kept
    # so browsing back through history shows the same explanation the
    # answer originally had, not results with no reason attached.
    match_info: Mapped[str] = mapped_column(SealedText(locked="{}"), default="{}")
    connected_ids: Mapped[str] = mapped_column(Text, default="[]")
    # The sentence-level citations the answer was drawn with: the rows
    # `ground_answer_sentences` produced, each a sentence, a note id, the
    # span inside that note and a label. Saved for the same reason
    # `match_info` is (INBOX 241, the owner: "the grounding, intext numbered
    # referencing, and sources that appeared in the ask subtab in notes,
    # dissappeared on reload and didnt persist. they didnt persist when I
    # reaccessed them through the history panel"). Recomputing them on read
    # was the alternative and is not equivalent: grounding is a function of
    # the answer *and* of the notes as they were, so a turn browsed back a
    # week later would silently get different numbers against the same
    # sentences. The sources list needs nothing here, it is built from
    # `raw_result_ids`, which this table has always kept.
    grounding: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    #: The whole answer, encrypted, while something it quotes is private; the columns above say so meanwhile
    #: (`entry/private_answers.py`, the only reader).
    sealed_answer: Mapped[str] = mapped_column(Text, default="", server_default="")
    #: No model wrote the answer (the composer did), so a reopened turn counts
    #: its support as the live one did (`grounding.composed_support`), never
    #: with the model counter and its draft warning (chatfoot L6, W1 A5).
    composed: Mapped[bool] = mapped_column(Boolean, default=False)
    # Pinned turns survive "clear history" and sort first: the same shape
    # Conversation.pinned already uses for saved chats.
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class Bookmark(Base, WorkspaceMixin, PermanentIds):
    """A saved link to somewhere outside the notebook.

    Notes and documents already link to *each other* ([[wiki links]],
    EntryLink): nothing held a link to the open web, which is what "an area
    where the user can store lists of links... bookmark commonly visited or
    favourite websites" (§30, directly requested) actually needs. Deliberately
    its own small table rather than bolted onto Entry: a bookmark has no
    body text to search or file, and forcing it through the note pipeline
    (auto-categorisation, embeddings) would be solving a problem this doesn't
    have."""

    __tablename__ = "bookmarks"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(SealedTitle(2000, locked="A private link"))
    title: Mapped[str] = mapped_column(SealedTitle(200, locked="A private link"), default="")
    note: Mapped[str] = mapped_column(SealedText(), default="")
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    # Free text, not a foreign key to a real folder table: asked for directly
    # ("should they be groupable... make sections and groups"), but a full
    # nested-folder model is a lot of new machinery (a tree table, drag-to-
    # move UI) for what a flat field mostly already buys. "Work/Reading"
    # (a "/" convention, the frontend's to render, not this column's to
    # enforce) gets most of real folders' value: grouping *and* a visual
    # hierarchy: without a second data model. Scalar default so the
    # additive auto-migrator backfills existing rows to "" (ungrouped).
    group_name: Mapped[str] = mapped_column(SealedTitle(120), default="")
    #: Tags, comma-joined (`repo/bookmarks.py` `clean_tags` writes it and `tag_list` reads it): a link in many
    #: places at once, which a single group cannot be. Scalar default so the additive auto-migrator backfills "".
    tags: Mapped[str] = mapped_column(SealedTitle(400), default="")
    #: A link you have been through: set when it is opened from the list or ticked by hand; an "Unread" filter is
    #: the reading list a saved link is usually for. Scalar default, so existing rows backfill to unread.
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    #: The look of the card (INBOX 827 L5). `icon` is "" (the site's own, else its kind's glyph), a Phosphor
    #: name as "ph:star" or an emoji; `color` is "" or a palette key (`repo/bookmarks.COLORS`). Scalar defaults,
    #: so the additive auto-migrator backfills "".
    icon: Mapped[str] = mapped_column(String(80), default="")
    color: Mapped[str] = mapped_column(String(20), default="")
    #: What the last fetch found (L3, and the stale-icon bug): the site's own icon as a `data:` address (nothing
    #: is requested from the site to draw it), the `og:image` it offers, made small, an excerpt and its text. Written only by
    #: `POST /bookmarks/{id}/refresh`, which needs the web switch; "" until then.
    #: Loaded on first read (PR 226 review): an icon is up to 60 KB and the text 20 KB, so a list of links loads
    #: neither; the list reads the two flags below, worked out in SQL, and the icon has its own route.
    favicon: Mapped[str] = mapped_column(SealedText(), default="", deferred_group="favicon")
    excerpt: Mapped[str] = mapped_column(SealedTitle(400), default="")
    page_text: Mapped[str] = mapped_column(SealedText(), default="", deferred_group="page_text")
    picture: Mapped[str] = mapped_column(SealedText(), default="", deferred_group="picture")
    #: What the page says of itself (`webclip.FACTS`: author, day, site, journal and place in it) as JSON, "" until a
    #: fetch finds any: citing the link fills itself in from them (L-documents-9600).
    facts: Mapped[str] = mapped_column(SealedText(), default="", server_default="")
    has_icon: Mapped[bool] = column_property(func.length(func.coalesce(favicon, "")) > 0)
    has_picture: Mapped[bool] = column_property(func.length(func.coalesce(picture, "")) > 0)
    has_text: Mapped[bool] = column_property(func.length(func.coalesce(page_text, "")) > 0)
    #: When it was last opened from the app; none until then. Not an edit, so a sync never carries it.
    opened_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)  # in the bin since (`entry/kept_bin.py`)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class Goal(Base, PermanentIds, WorkspaceMixin):
    """A goal or a list (Brief 98): titled, ticked-off items with progress. `kind` is "goal" (`target_date`, achieved with `done_at`) or "list".
    `term` (L-chat-304) is short, medium, long, someday or "". `repeat` (daily, weekly, monthly; lists only), its `period_start` and the JSON
    `history` of past periods are L-chat-303 (`repo/goal_repeat.py`). `workspace_id` is its space, NULL for none: shown everywhere (L-general-8440).
    Additive columns: `_add_missing_columns` puts them on an old database."""

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(SealedTitle(200, locked="A private goal"))
    kind: Mapped[str] = mapped_column(String(8), default="goal")
    target_date: Mapped[str] = mapped_column(String(10), default="")
    done_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    term: Mapped[str] = mapped_column(String(8), default="")
    repeat: Mapped[str] = mapped_column(String(8), default="")
    period_start: Mapped[str] = mapped_column(String(10), default="")
    history: Mapped[str] = mapped_column(SealedText(), default="")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)  # in the bin since (`entry/kept_bin.py`)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    #: When the goal, a step or a note of it last changed (`core/changed.py`); None before that.
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    workspace_id: Mapped[str | None] = mapped_column(String, default=None, index=True)
    #: Private in its own right, as a contact can be: it came out of a private space that was deleted, or was kept private.
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class GoalItem(Base):
    """One line of a goal or list; `done_at` is set when it is ticked. Deleted with its goal."""

    __tablename__ = "goal_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(SealedTitle(300, locked="A private step"))
    done_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: The reminder this step is (L-chat-292); ticking that reminder ticks the step (`repo/goal_reminders.py`).
    #: Additive: `_add_missing_columns` puts it on an existing database.
    reminder_id: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class EntryBookmark(Base):
    """A note referencing a saved bookmark, so it shows up in that note's
    own References alongside its [[wiki links]] to other notes (asked for
    directly: "attach a bookmark to a note... show up in References").

    A plain join row, not folded into EntryLink: EntryLink connects two
    Entries, and a Bookmark is deliberately not an Entry (see Bookmark's own
    docstring): reusing that table would mean either a nullable
    target-kind column on every existing link row, or a fake Entry made
    just to hold a URL. Its own tiny table costs nothing and touches
    nothing already working."""

    __tablename__ = "entry_bookmarks"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"))
    bookmark_id: Mapped[int] = mapped_column(ForeignKey("bookmarks.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class DocumentBookmark(Base):
    """The same reference as EntryBookmark, for a Document instead of a note
    (asked about directly: "should bookmarks show in documents... as well?").
    Its own table rather than a nullable entry_id/document_id pair on one
    table: Document and Entry are already deliberately separate (see
    Document's own docstring), so a single join table would need to know
    which foreign key was live on any given row."""

    __tablename__ = "document_bookmarks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    bookmark_id: Mapped[int] = mapped_column(ForeignKey("bookmarks.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class Reminder(Base, WorkspaceMixin, PermanentIds, EventFields):
    """A reminder, optionally attached to an entry."""

    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id"), default=None)
    #: WORLD_CLASS_PLAN 1.3 (row 15): a reminder about a document. A board or
    #: a map is an `Entry`, so `entry_id` already covers those; a document is
    #: its own table. At most one of the two is set (`routes_reminders`).
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"), default=None, index=True)
    #: Sealed in a private space (INBOX 1727); a notification says "A private reminder".
    text: Mapped[str] = mapped_column(SealedTitle(500, locked="A private reminder"))
    due_at: Mapped[datetime] = mapped_column(DateTime)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    # Scalar defaults so the additive auto-migrator backfills existing rows.
    priority: Mapped[str] = mapped_column(String(10), default="normal")  # low|normal|high
    #: none|daily|weekly|monthly, or a rule `recognise.stored_repeat` keeps as
    #: itself ("FREQ=MONTHLY;BYDAY=-1FR", TIMELINE_PLAN 11 row 8). SQLite
    #: does not hold a VARCHAR to its length; the 80 is for the record.
    recurring: Mapped[str] = mapped_column(String(80), default="none")
    #: An early alert, minutes before `due_at` ("1 day before"); None for none.
    #: Additive: `_add_missing_columns` puts it on an existing database.
    alert_minutes: Mapped[int | None] = mapped_column(Integer, default=None)
    #: The day a monthly or yearly repeat means (29 to 31), kept when a short month clamps `due_at`; null: the due day. Cleared on a move (Brief 101b).
    repeat_day: Mapped[int | None] = mapped_column(Integer, default=None)
    #: The zone a repeat is counted in when it is not the person's (`ics_zones.zone_key`): `repeat_day`, `skip_dates` and the rule's days are that zone's. Null: theirs.
    repeat_zone: Mapped[str | None] = mapped_column(String(120), default=None)
    #: A repeat's left-out days, a JSON list (`ai/event_times.skipped`): a calendar's excluded and moved times; null: none.
    skip_dates: Mapped[str | None] = mapped_column(Text, default=None)
    #: L-general-750, 751: detail beyond the words (sealed in a private space); `people` is a JSON list; importance normal|important|critical, apart from `priority`.
    description: Mapped[str] = mapped_column(SealedText(locked=""), default="")
    location: Mapped[str] = mapped_column(SealedTitle(200, locked=""), default="")
    people: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")
    importance: Mapped[str] = mapped_column(String(10), default="normal")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    #: In the recycle bin since then (WORLD_CLASS_PLAN 5 item 10); null is live, hidden by `_hide_binned`.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: When it was ticked off, for the weekly review's "reminders done"; stamped by `_stamp_done_at` below, not by each of the four places that tick one.
    done_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


@event.listens_for(Reminder.recurring, "set", active_history=True)
def _a_new_repeat_is_the_persons(target, value, oldvalue, initiator):  # noqa: ANN001
    """A repeat changed here is counted on the person's own clock; an import sets its zone after."""
    if isinstance(oldvalue, str) and value != oldvalue:
        target.repeat_zone = None


@event.listens_for(Reminder.done, "set")
def _stamp_done_at(target, value, oldvalue, initiator):  # noqa: ANN001
    if value and oldvalue is not True:
        target.done_at = utcnow()
    elif not value:
        target.done_at = None


class NoteScore(Base, WorkspaceMixin):
    """How faded one note is, computed nightly rather than per request.

    Resurfacing (WORLD_CLASS_PLAN 15, I4) shows three notes a day that are
    slipping out of reach: old, unlinked, unopened. Working that out means
    counting links and reads for every note in the notebook, which is a scan
    nobody should pay for while waiting for a page to paint, and it barely
    changes between one day and the next. So it is a stored number, refreshed
    by `ai/resurface.compute_scores`, and the request-time step is a sort plus
    a cosine against whatever the person is looking at now.

    One row per note, replaced rather than appended: this is a cache of a
    derivable fact, not a history. `AuditLog` is where history lives.
    """

    __tablename__ = "note_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), unique=True)
    #: 0 to 1, higher means more faded. The parts are kept beside it because a
    #: score nobody can explain is a score nobody will trust: the panel can say
    #: "you wrote this 120 days ago, it links to nothing, and you have not
    #: opened it" instead of "0.82".
    score: Mapped[float] = mapped_column(Float, default=0.0)
    age_days: Mapped[int] = mapped_column(Integer, default=0)
    link_count: Mapped[int] = mapped_column(Integer, default=0)
    access_count: Mapped[int] = mapped_column(Integer, default=0)
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class DerivedFact(Base):
    """One thing the app worked out about a note, rather than something the
    person wrote (WORLD_CLASS_PLAN 15, I1 and I9).

    **Why this gets a table when corrections did not.** `ai/learning.py`
    keeps corrections in `AuditLog`, and its docstring says why: one store
    already existed with the index, retention and compaction a second would
    need again. A derived fact is the opposite case. It carries a span into
    the note it came from, the model that produced it, a confidence, and a
    lifecycle (edited, deleted, reset) that a log of things that happened has
    no room for and should not grow: an audit row is a fact about the past
    and is never edited, and every column below exists to be edited.

    **The lifecycle is the whole feature**, so it is worth naming what each
    column is for rather than leaving it to be inferred:

    - `edited_by_user` plus `original_text`: the person's correction wins over
      every later run, and "reset to what the model said" needs the model's
      own words kept beside it. A run never overwrites a row with this set.
    - `deleted_at`: a tombstone rather than a `DELETE`, because a deleted fact
      must not be re-derived by the next run, and the only way to know that a
      second time is to remember the first. `learning.record(kind=
      "delete_fact")` is written at the same moment, which is the half the
      corrections loop learns from; this half is what stops the re-derivation.
    - `span_start`/`span_end`: offsets into the note's content as it was read,
      carried out of the derivation rather than re-found afterwards. Re-finding
      a sentence in a note that contains it twice lands on the wrong one, and
      a span that does not point at its own text is a provenance claim the app
      cannot keep.

    Not workspace-scoped: every row points at an entry, and `Entry` carries
    `WorkspaceMixin`, so the listing joins the note and inherits the filter
    (and the private and binned filters with it) instead of keeping a second
    copy of the answer that can disagree with the first.
    """

    __tablename__ = "derived_facts"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    #: `claim`, `question`, `tension` or `answered` (`facts.KINDS`);
    #: `duplicate`, `entity` and `date` are the kinds still to come.
    kind: Mapped[str] = mapped_column(String(20), index=True)
    text: Mapped[str] = mapped_column(Text)
    span_start: Mapped[int] = mapped_column(Integer, default=0)
    span_end: Mapped[int] = mapped_column(Integer, default=0)
    #: Which model decided this, or `local` when the pass needed none. Never
    #: empty: "who said this" is the first question anyone asks of a derived
    #: row, and a blank answer is worse than an honest "no model was involved".
    model: Mapped[str] = mapped_column(String(80), default="local")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    edited_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    original_text: Mapped[str | None] = mapped_column(Text, default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: The night run that derived this row (`NightRun.id`), so the morning
    #: card and its review list can speak about one pass. Null on rows from
    #: before runs were recorded; they still list under /learned.
    run_id: Mapped[int | None] = mapped_column(Integer, default=None, index=True)
    #: JSON, for the pair kinds (`tension`, `answered`): the other side's
    #: fact, note, words and span, the pair key that stops a dismissed pair
    #: being found again, and the model's one-line reason. Null for a claim
    #: or a question, which are one sentence of one note.
    payload: Mapped[str | None] = mapped_column(Text, default=None)


class DerivedTension(Base):
    """One pair of notes that disagree, as the notebook knows it now
    (WORLD_CLASS_PLAN B4: the derived tensions table).

    **A view, never a source.** Every row is rebuilt by `ai/tensions.rebuild`
    from three things that are each kept elsewhere: the tension events
    (`AuditLog`, `entity_type="tension"`: found by a scan, accepted,
    dismissed), the night shift's tension facts (`DerivedFact`), and the
    `contradicts` links. Dropping the table loses nothing, and rebuilding it
    from scratch gives the same rows (the B4 gate). It exists so the
    Tensions widget can list what was found without asking a model again:
    before it, a scan's findings lived only in the response that carried them.

    `event_id` is the event the row cites (B4: "every derived row cites its
    source event"): the scan's own event, the link's creation, or for a night
    finding the later note's newest event at the time it was read. `pair` is
    `"low:high"` by note id, so one pair is one row whichever side found it.

    Not workspace-scoped and not filtered here: the listing joins both notes,
    so a note made private, binned or in another space hides its pairs the
    moment that happens, with nothing here to keep in step.
    """

    __tablename__ = "tensions"

    id: Mapped[int] = mapped_column(primary_key=True)
    pair: Mapped[str] = mapped_column(String(40), unique=True)
    earlier_id: Mapped[int] = mapped_column(Integer, index=True)
    later_id: Mapped[int] = mapped_column(Integer, index=True)
    #: `open`, `accepted` (a `contradicts` link joins them) or `dismissed`.
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    #: Who decided it: a model's name, `local` (the night shift's rule), or
    #: `person` for a link someone made by hand.
    model: Mapped[str] = mapped_column(String(80), default="local")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: `scan`, `night` or `link`: which source the row's finding came from.
    source: Mapped[str] = mapped_column(String(12), default="scan")
    source_id: Mapped[int | None] = mapped_column(Integer, default=None)
    event_id: Mapped[int | None] = mapped_column(Integer, default=None)


class NightRun(Base):
    """One pass of the night shift (WORLD_CLASS_PLAN 15, I1: `night_runs`).

    Written by `facts.run` in the same transaction as the facts it stamps,
    so a pass that dies halfway leaves neither (the caller rolls back), and a
    row always describes facts that exist or existed. `counts` is what the
    pass derived by kind, as it was derived; the
    card recounts what is still visible (a fact deleted since, or a note made
    private since, no longer counts), and keeps this as the record.
    """

    __tablename__ = "night_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    #: "manual" (`POST /night/run`) or "scheduled" (`ai/autonomous.py`).
    trigger: Mapped[str] = mapped_column(String(20), default="manual")
    scanned: Mapped[int] = mapped_column(Integer, default=0)
    derived: Mapped[int] = mapped_column(Integer, default=0)
    tokens_spent: Mapped[int] = mapped_column(Integer, default=0)
    budget: Mapped[int] = mapped_column(Integer, default=0)
    #: "done", or "budget" when the pass stopped inside its token budget.
    stopped_reason: Mapped[str] = mapped_column(String(20), default="done")
    #: The model that narrowed this pass's candidates, or "local".
    model: Mapped[str] = mapped_column(String(80), default="local")
    counts: Mapped[dict] = mapped_column(JSON, default=dict)


class EntryRevision(Base):
    """A note's text as it was before an edit.

    The recycle bin covers deletion; nothing covered editing, so rewriting a
    note destroyed what it used to say with no way back. Revisions are written
    before the change lands, so the newest one is always the version being
    replaced.
    """

    __tablename__ = "entry_revisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    content: Mapped[str] = mapped_column(PackedText)
    tags: Mapped[str] = mapped_column(SealedText(locked="[]"), default="[]")  # sealed with a private note (L-general-779)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class EntryOpen(Base):
    """How often a note was opened on one day (WORLD_CLASS_PLAN section 17
    row 5, "most opened this month").

    `Entry.access_count` is all time, and "this month" cannot be read off a
    running total, so each open adds one to its day's row (`entry.opens.
    record_open`). A row per note per day, not per open: the dashboard asks
    for thirty days at a time, and a year of daily reading is a few thousand
    rows rather than a few hundred thousand.
    """

    __tablename__ = "entry_opens"
    __table_args__ = (UniqueConstraint("entry_id", "day", name="uq_entry_opens_entry_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    #: The UTC day, as `YYYY-MM-DD`, so a range is a string comparison.
    day: Mapped[str] = mapped_column(String(10), index=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class EntryDate(Base):
    """What a relative time phrase in a note meant, on the day it was written.

    "Tomorrow" is correct when it is typed and misleading forever afterwards,
    and nothing recorded what it resolved to (roadmap §10A). The phrase is
    kept alongside the date deliberately: the resolution is a rule, not a
    fact, and a reader can only disagree with it if they can see both.

    `precision` says how exact the phrase was, "last week" did not mean a
    day, and rendering it as one would invent precision the writer never used.
    """

    __tablename__ = "entry_dates"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    phrase: Mapped[str] = mapped_column(String(60))
    at: Mapped[datetime] = mapped_column(DateTime)
    precision: Mapped[str] = mapped_column(String(10), default="day")
    #: A written range's last day ("3 to 7 March"), precision "range"; the
    #: calendar draws the note across the days between (decision 13).
    until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class BoardLibrary(Base):
    """A library of reusable board items (WHITEBOARD_PLAN decision 25): the
    person's own "Yours", one made by hand, or one brought in from a file.
    Notebook-wide rather than per space, like the app's settings: a saved
    flowchart shape is a tool, not a note. The built-in sets are static files
    (`frontend/board-library/`), never rows, so an upgrade can improve them."""

    __tablename__ = "board_libraries"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    #: "yours" (the default one), "custom" (made by hand) or "imported".
    kind: Mapped[str] = mapped_column(String(12), default="custom")
    sort: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, onupdate=stamp)


class BoardLibraryItem(Base, PermanentIds):
    """One saved thing: a selection, a shape, a style or palette, a preset, a
    branch or a whole board as a template. Placing one makes independent rows
    that remember `library_ref` (decision 25), so a later edit here never
    reaches a board. `deleted_at` is the library's bin, with Undo."""

    __tablename__ = "board_library_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    library_id: Mapped[int] = mapped_column(ForeignKey("board_libraries.id"), index=True)
    #: element | shape | style | palette | preset | branch | template
    kind: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(120))
    tags: Mapped[list | None] = mapped_column(JSON(none_as_null=True), default=None)
    payload: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), default=None)
    favourite: Mapped[bool] = mapped_column(Boolean, default=False)
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=stamp, onupdate=stamp)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, index=True)


class BoardLibraryMark(Base):
    """Favourite and recent for a built-in entry, which has no row of its own:
    keyed `"<set>/<key>"`."""

    __tablename__ = "board_library_marks"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    favourite: Mapped[bool] = mapped_column(Boolean, default=False)
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


from tessellate.core.database_models_jobs import ActivityRun, DurableJob, JobRun, JobRunLog  # noqa: E402
from tessellate.core.database_models_promises import PromiseMark  # noqa: E402
from tessellate.core.database_models_goals import GoalLink, GoalNote  # noqa: E402
from tessellate.core.database_models_review import ReviewCard  # noqa: E402
from tessellate.core.database_models_styles import CitationStyle  # noqa: E402
from tessellate.core.database_models_more import (  # noqa: E402  (moved whole)
    AuditLog,
    BinnedReading,
    Document,
    DocumentAiEdit, DocumentAskTurn,
    DocumentLink,
    DocumentRevision, DocumentVector,
    MediaUpload,
    PageRead,
    Recording,
    UserPreference,
    WhiteboardNode,
    WhiteboardObject,
    WhiteboardSketch,
)
from tessellate.core.database_contacts import Contact, ContactInteraction, ContactNote, ContactRelation  # noqa: E402  (L-general-747; exported below)

# The model names the rest of the code imports from here (the models facade); plain_reason comes from database_base.
__all__ = ["ActivityRun", "AuditLog", "BinnedReading", "Contact", "ContactInteraction", "ContactNote", "ContactRelation", "DocumentLink", "DurableJob", "JobRun", "JobRunLog",
           "PageRead", "PromiseMark", "UserPreference", "WhiteboardNode", "plain_reason",
           # Imported by other modules (some inside functions), so listed here as exports.
           "DocumentVector", "ENTITY_KINDS", "GoalLink", "LIKE_ESCAPE", "LINK_TYPES", "LINK_TYPE_INVERSES", "NOTES_WRITTEN", "NOTE_FIELD_KINDS", "CitationStyle", "ReviewCard",
           "UNCATEGORISED", "UNCOUNTED", "WRITTEN_MODELS", "logged_thread", "note_commit", "notes_written_since", "writes", "writes_total"]  # fmt: skip


_SEALED_COLUMNS.update(
    {
        Document: ("title", "content", "threads", *FILED),
        DocumentRevision: ("title", "content", "name"),
        DocumentAiEdit: ("instruction", "selection_excerpt", "before_content", "after_content"), DocumentAskTurn: ("question", "answer"),
        Entry: ("board_settings", "tags", "suggested_tags", "discarded_tags", "source_url", "source_title", "filing_proposal", "filing_offer", "binned_category"), WhiteboardSketch: ("data",), WhiteboardObject: ("data",), EntryRevision: ("tags",),  # L-whiteboard-164, L-general-779
        WhiteboardNode: ("comments",),  # L-whiteboard-204
        Conversation: ("title", "messages", "folder"), Category: ("name", "description"), NoteGroup: ("name",),
        AskTurn: ("question", "answer", "when_phrase", "match_info", "grounding"),
        Reminder: ("text", "description", "location", "people"),
        Goal: ("title", "history"), GoalItem: ("text",),
        Bookmark: ("url", "title", "note", "group_name", "tags", "favicon", "excerpt", "page_text", "picture", "facts"),
        PageRead: ("text", "caption", "regions"),
        BinnedReading: ("text", "caption", "regions", "label"),
        Recording: ("title", "segments", "markers", *FILED),
        MediaUpload: ("original_name", "ocr_text", "caption", "vision_ocr_text", *FILED),
        Attachment: ("filename", "ocr_text", "caption", "vision_ocr_text", *FILED),
    }
)


_SPACE_SEALED.extend((Conversation, AskTurn, Reminder, Bookmark, Recording, MediaUpload, Attachment, Category, NoteGroup, Goal))

# A goal is private by its space or its own flag, as a contact is; a step goes as its goal does.
_OWN_PRIVATE[Goal] = "is_private"
_SEALED_BY_OWNER[GoalItem] = (Goal, "goal_id")

changed.listen(Goal, GoalItem, GoalNote)  # what a sync has to know of a change

# Last: the hooks of every module that loads later run after the schema's own, and are never added to a list a save is walking.
from tessellate.core import session_events  # noqa: E402

session_events.begin()
