"""Private spaces: membership is the privacy (INBOX 1727).

Everything in a private space is sealed as a private note is: a note or a
board through `manager_private.set_private`, the one crypto path, and a document
through the same key by `database.SealedText`, whose hook encrypts every
write to a private row. `sealed_by_space` records that the space did it, so
"Make it ordinary" on the way out unseals only those; a note private before
it came in stays private.

Every function here needs the vault key (the caller has unlocked the private
spaces); with no key `seal_member` refuses rather than leave a row readable.
"""

from __future__ import annotations

import importlib

from sqlalchemy import func, select, update
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from tessellate.core.session_events import on_session
from tessellate.core import chat_folders, database, deps, event_words, vault
from tessellate.core.database import (
    private_step_reminders,
    AskTurn,
    Conversation,
    Document,
    DocumentAiEdit,
    DocumentAskTurn,
    DocumentRevision,
    Entry,
    Reminder,
    Recording,
    Bookmark,
    MediaUpload,
    Attachment,
    Space,
    seal_row,
    unseal_row,
)
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import private_answers, private_board, private_log, private_sets
from tessellate.repo import conversations as conversations_repo

#: The note's Private switch, locked on inside a private space.
MOVE_OUT_TO_SHARE = "Move it out of this space to share it."

#: What the activity log says for a private document instead of its title.
PRIVATE_DOCUMENT_LABEL = "a private document"


class VaultLocked(RuntimeError):
    """Sealing needs the key, and none is loaded for this caller."""


class NeedsKey(RuntimeError):
    """A save or a restore needs the encryption key and it is not loaded; the
    message is the sentence the person is told (the route answers 409)."""


def private_space_ids(session: Session) -> set[str]:
    return set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))


def is_private_space(session: Session, space_id: str | None) -> bool:
    return bool(space_id) and space_id in private_space_ids(session)


def visible_title(session: Session, document: Document) -> str:
    """A document's title where a public page shows it: the label for a private one, or one in a private space."""
    if document.is_private or is_private_space(session, document.workspace_id):
        return PRIVATE_DOCUMENT_LABEL[0].upper() + PRIVATE_DOCUMENT_LABEL[1:]
    return document.title


def audit_title(session: Session, document: Document) -> str:
    """The activity log's words for a document: never a private one's title,
    nor one about to be sealed by the space it is made in."""
    space = document.workspace_id or session.info.get("workspace_id")
    if document.is_private or is_private_space(session, space):
        return PRIVATE_DOCUMENT_LABEL
    return (document.title or "")[:80]


def _key() -> bytes:
    from tessellate.core import vault

    key = vault.key()
    if key is None:
        raise VaultLocked("unlock the private spaces first")
    return key


def starts_private(ask: bool | None = None) -> bool:
    """INBOX 1695: a new note is sealed from its first write, by its own ask,
    else by Settings' "New notes start private". A locked vault refuses rather
    than saving it in the clear."""
    from tessellate.core import deps, vault

    if ask is None:
        ask = bool(deps.get_config().get_preference("new_notes_private", False))
    if ask and vault.key() is None:
        raise VaultLocked(vault.LOCKED)
    return ask


def seal_new(session: Session, entry: Entry, sealed: bool) -> None:
    """Seal a note just created (before its first commit) when it starts private."""
    if sealed:
        manager_private = importlib.import_module("tessellate.entry.manager_private")
        manager_private.set_private(session, entry, True)
        session.commit()


def seal_entry(session: Session, entry: Entry) -> bool:
    """A note or board joins a private space. True when this sealed it."""
    _key()
    sealed = False
    if not entry.is_private:
        manager_private = importlib.import_module("tessellate.entry.manager_private")
        if not manager_private.set_private(session, entry, True):
            raise VaultLocked("unlock the private spaces first")
        entry.sealed_by_space = True
        sealed = True
    elif not entry.sealed_by_space:
        _log_shut_away(session, entry)
    _seal_files(_entry_files(session, entry), True)
    if entry.is_board:
        private_board.seal_board_items(session, entry, _key(), hide_log=True)
    return sealed


def unseal_entry(session: Session, entry: Entry) -> bool:
    """"Make it ordinary": only what the space sealed. True when unsealed."""
    if not (entry.is_private and entry.sealed_by_space):
        return False
    _key()
    manager_private = importlib.import_module("tessellate.entry.manager_private")
    if not manager_private.set_private(session, entry, False):
        raise VaultLocked("unlock the private spaces first")
    entry.sealed_by_space = False
    _seal_files(_entry_files(session, entry), False)
    return True


def _document_history(session: Session, document_id: int) -> list:
    rows: list = list(session.scalars(select(DocumentRevision).where(DocumentRevision.document_id == document_id)))
    rows += list(session.scalars(select(DocumentAiEdit).where(DocumentAiEdit.document_id == document_id)))
    rows += list(session.scalars(select(DocumentAskTurn).where(DocumentAskTurn.document_id == document_id)))
    return rows


def seal_document(session: Session, document: Document, at: str = "") -> bool:
    """A document joins a private space: its text, title, comments, history
    and AI edits are encrypted, its search row goes, its activity lines
    stop naming it."""
    _key()
    if document.is_private:
        if not document.sealed_by_space:
            _log_shut_away(session, document)
        return False
    importlib.import_module("tessellate.entry.private_files").owe_scrub(session)
    private_answers.hold(session, private_answers.of_document(document))
    document.is_private = True
    document.sealed_by_space = True
    seal_row(document, every_column=True)
    session.flush()
    for row in _document_history(session, document.id):
        seal_row(row, every_column=True)
    session.execute(
        update(AuditLog)
        .where(AuditLog.entity_type == "document", AuditLog.entity_id == document.id,
               func.coalesce(AuditLog.detail, "").not_like(f"{event_words.SWITCH}%"))  # when it was private before: no words
        .values(detail=PRIVATE_DOCUMENT_LABEL)
    )
    _log_document_switch(session, document, True, at)
    importlib.import_module("tessellate.entry.manager_private").reminders_follow(session, document.id, True, "document_id")
    importlib.import_module("tessellate.search.index").touch(session, "documents", document.id)
    return True


def unseal_document(session: Session, document: Document, at: str = "") -> bool:
    if not (document.is_private and document.sealed_by_space):
        return False
    _key()
    document.is_private = False
    document.sealed_by_space = False
    unseal_row(document)
    session.flush()
    private_answers.release(session, "document", document.id)
    for row in _document_history(session, document.id):
        unseal_row(row)
    _log_document_switch(session, document, False, at)
    importlib.import_module("tessellate.entry.manager_private").reminders_follow(session, document.id, False, "document_id")
    importlib.import_module("tessellate.search.index").touch(session, "documents", document.id)
    return True


def switch(session: Session, row: Entry | Document, private: bool, at: str = "") -> None:
    """One note, board or document made private or readable by itself, in no private space, as `sync` settles it (`at`:
    when that was done on the other computer). The log says it, for the next comparison (`sync_facts.marks`)."""
    if isinstance(row, Entry):
        manager_private = importlib.import_module("tessellate.entry.manager_private")
        if not manager_private.set_private(session, row, private, at=at):
            raise VaultLocked("unlock the private spaces first")
        return
    if private:
        seal_document(session, row, at)
    else:
        row.sealed_by_space = True  # what `unseal_document` opens
        unseal_document(session, row, at)
    row.sealed_by_space = False


def held_shut(session: Session, row: Entry | Document) -> bool:
    """Private for as long as it is where it is: sealed by its private space, or private of its own inside one."""
    return bool(row.sealed_by_space) or (bool(row.is_private) and is_private_space(session, row.workspace_id))


def stays_home(row: Entry | Document, private: set[str]) -> bool:
    """In a private space (`private`: `private_space_ids`, read once for a list), however it was sealed: another
    computer hears that it is shut away and nothing of what it says."""
    return bool(row.sealed_by_space) or row.workspace_id in private


def _log_shut_away(session: Session, row: Entry | Document) -> None:
    """Private already, and now in a private space: a closing of its own, so a copy opened on another computer since the
    first one is shut too. Said once a stay: the seal runs again over a space whose sealing was cut short."""
    facts = importlib.import_module("tessellate.entry.sync_facts")
    kind = "document" if isinstance(row, Document) else "entry"
    if facts.last_switch(session, kind, row.id) != facts.SHUT_AWAY:
        importlib.import_module("tessellate.entry.manager").log_action(session, "edited", kind, row.id, facts.SHUT_AWAY)


def _log_document_switch(session: Session, document: Document, private: bool, at: str) -> None:
    manager = importlib.import_module("tessellate.entry.manager")
    facts = importlib.import_module("tessellate.entry.sync_facts")
    manager.log_action(session, "edited", "document", document.id, facts.switched(private, at))


def _members(session: Session, space_id: str) -> tuple[list[Entry], list[Document]]:
    from tessellate.core.database import impersonate_workspace
    from tessellate.entry.bin import including_binned

    # Every row of the space, whatever space the request names ("" is no
    # space filter; "all" would still drop a space hidden from All spaces).
    with including_binned(session), impersonate_workspace(session, ""):
        entries = list(session.scalars(select(Entry).where(Entry.workspace_id == space_id)))
        documents = list(session.scalars(select(Document).where(Document.workspace_id == space_id)))
    return entries, documents


#: What a private space owns outright (`database._SPACE_SEALED`, L697).
SPACE_OWNED = (Conversation, AskTurn, Reminder, Bookmark, Recording, MediaUpload, Attachment, database.Contact, database.Category,
               database.NoteGroup, database.Goal)


def file_of(row: object):  # noqa: ANN201  # Path | None
    """Where a recording's, library upload's or note file's bytes are on disk."""
    from tessellate.core import deps, paths, recordings

    config = deps.get_config()
    try:
        if isinstance(row, Recording):
            return recordings.path_of(row) if row.filename else None
        if isinstance(row, MediaUpload):
            return paths.contained(config.data_dir / "media", row.filename or "")
        if isinstance(row, Attachment):
            return paths.contained(config.uploads_dir, row.stored_name or "")
    except paths.OutsideFolder:
        return None
    return None


def _seal_files(rows: list, sealed: bool) -> int:
    """L-world-class-52: the bytes go with the row, sealed or written back plain."""
    from tessellate.core import sealed_files
    from tessellate.entry import private_files

    _key()
    count = 0
    # L-general-792: the sweep and the request path write a file's seal under
    # this lock; a space's own seal is a writer too.
    with private_files._settling:
        for row in rows:
            path = file_of(row)
            if path is not None:
                count += int(sealed_files.seal(path) if sealed else sealed_files.unseal(path))
    return count


def _entry_files(session: Session, entry: Entry) -> list:
    from tessellate.core.database import impersonate_workspace

    with impersonate_workspace(session, ""):
        return list(session.scalars(select(Attachment).where(Attachment.entry_id == entry.id)))


def _owned_rows(session: Session, space_id: str) -> list:
    """The chats, Ask box turns, reminders, links, recordings and files the space holds: sealed while
    it is private (`database._SPACE_SEALED`), whatever their own fields say."""
    from tessellate.core.database import impersonate_workspace
    from tessellate.entry.bin import including_binned

    with including_binned(session), impersonate_workspace(session, ""):
        rows = [row for model in SPACE_OWNED for row in session.scalars(select(model).where(model.workspace_id == space_id))]
        #: And what lies on its scratch board, which has no board note to be sealed with.
        for item in (database.WhiteboardNode, database.WhiteboardSketch, database.WhiteboardObject):
            rows += session.scalars(select(item).where(item.workspace_id == space_id, item.board_id.is_(None)))
    return _with_contact_log(session, rows)


def _with_contact_log(session: Session, rows: list) -> list:
    """A contact's log and a goal's steps have no space of their own: they go with their owner (L-general-747, 8440)."""
    contact_ids = [row.id for row in rows if isinstance(row, database.Contact)]
    if contact_ids:
        log = database.ContactInteraction
        rows = [*rows, *session.scalars(select(log).where(log.contact_id.in_(contact_ids)))]
    goal_ids = [row.id for row in rows if isinstance(row, database.Goal)]
    if goal_ids:
        step = database.GoalItem
        rows = [*rows, *session.scalars(select(step).where(step.goal_id.in_(goal_ids)))]
    return rows


#: At most this many of a private space's notes go to one chat turn.
CHAT_NOTES = 5
#: How many of its newest notes a turn looks through: the space's notes are
#: out of the search index and the vectors, so they are read here instead.
CHAT_SCAN = 400


def chat_notes(session: Session, question: str, have: set[int] = frozenset()) -> list[Entry]:  # type: ignore[assignment]
    """A private space's own notes for a chat opened inside it, while it is
    open (INBOX 1727): sealed notes are in no index, so they are matched here
    by the question's words, best first. Anywhere else, or locked, nothing."""
    from tessellate.core import private_turn, vault
    from tessellate.search.query import search_terms

    space = session.info.get("workspace_id")
    if not session.info.get(private_turn.IN_PRIVATE_SPACE) or vault.key() is None or not space:
        return []
    from tessellate.entry import manager_text

    rows = session.scalars(
        select(Entry)
        .where(Entry.workspace_id == space, Entry.is_private.is_(True), Entry.is_board.is_(False), Entry.is_deleted.is_(False))
        .order_by(Entry.id.desc())
        .limit(CHAT_SCAN)
    ).all()
    terms = search_terms(question)
    scored = []
    for entry in rows:
        if entry.id in have:
            continue
        text = manager_text.readable_content(entry).lower()
        score = sum(term in text for term in terms)
        if score:
            scored.append((score, entry))
    scored.sort(key=lambda pair: -pair[0])
    return [entry for _score, entry in scored[:CHAT_NOTES]]


def seal_space_members(session: Session, space_id: str) -> int:
    """Seal everything in a private space that is not sealed yet. Idempotent,
    so a run cut short finishes on the next call. Returns how many it sealed."""
    entries, documents = _members(session, space_id)
    count = 0
    private_tags = importlib.import_module("tessellate.entry.private_tags")
    with private_tags.forgetting_once(session):
        for entry in entries:
            if not entry.is_private:
                count += int(seal_entry(session, entry))
            elif not entry.sealed_by_space:
                _log_shut_away(session, entry)
    for document in documents:
        count += int(seal_document(session, document))
    _seal_owned(session, _owned_rows(session, space_id))
    private_log.hide_scratch(session, space_id)
    _claim_folders(session, space_id)
    return count


def _claim_folders(session: Session, space_id: str) -> None:
    """The chat folders only this private space uses leave the plain list for its sealed one."""
    if vault.key() is not None:
        chat_folders.claim(deps.get_config(), space_id, conversations_repo.folders_only_in(session, space_id))


def _seal_owned(session: Session, owned: list) -> None:
    from tessellate.repo import other_names as names  # it seals before the row does, while they are readable

    for row in owned:
        if isinstance(row, database.Contact):
            names.seal(session, row)
        seal_row(row, every_column=True)
    private_log.hide_rows(session, owned)
    _seal_files(owned, True)


def _unseal_owned(session: Session, owned: list) -> None:
    from tessellate.entry import private_files
    from tessellate.repo import other_names as names

    for row in owned:
        unseal_row(row)
        if isinstance(row, database.Contact):
            RELINK_CONTACT(session, row)
            names.unseal(session, row)
    private_log.show_rows(session, owned)
    _seal_files(owned, False)
    private_files.read_after_commit(session, owned)


def seal_step_reminders(session: Session, ids: set[int]) -> None:
    """The reminders of a private goal's steps, sealed, out of the search index and unworded in the log."""
    from tessellate.entry.bin import including_binned

    ids = {i for i in ids if i is not None}
    if not ids or vault.key() is None:
        return
    with session.no_autoflush, including_binned(session), database.impersonate_workspace(session, ""):
        rows = list(session.scalars(select(Reminder).where(Reminder.id.in_(ids))))
        for row in rows:
            seal_row(row, every_column=True)
        if rows:
            private_log.hide_rows(session, rows)
            _hide_unwritten_lines(session, ids)
            importlib.import_module("tessellate.entry.private_files").owe_scrub(session)


def _hide_unwritten_lines(session: Session, ids: set[int]) -> None:
    """The log line of a reminder made in this same write is not in the table yet, so `hide_rows` cannot reach it."""
    for line in session.new:
        if isinstance(line, AuditLog) and line.entity_type == "reminder" and line.entity_id in ids:
            line.detail, line.payload = event_words.PRIVATE_LABELS["reminder"], None


def _newly(obj, names: tuple[str, ...]) -> bool:  # noqa: ANN001
    state = sa_inspect(obj)
    return not state.has_identity or any(state.attrs[name].history.has_changes() for name in names)


def _in_a_private_goal(session: Session, step) -> bool:  # noqa: ANN001
    goals = database.Goal.__table__
    held = session.identity_map.get(sa_inspect(database.Goal).identity_key_from_primary_key((step.goal_id,)))
    if held is not None:
        return bool(held.is_private)
    return bool(session.connection().execute(select(goals.c.is_private).where(goals.c.id == step.goal_id)).scalar())


@on_session("before_flush")
def _seal_new_step_reminders(session, flush_context, instances):  # noqa: ANN001, ANN202
    """Whichever route links a reminder to a private goal's step, or makes a goal with steps private: the
    reminder is sealed in the same write."""
    ids: set[int] = set()
    steps = database.GoalItem.__table__
    with session.no_autoflush:
        for obj in [*session.new, *session.dirty]:
            if isinstance(obj, database.GoalItem) and obj.reminder_id is not None and _newly(obj, ("reminder_id", "goal_id")):
                if _in_a_private_goal(session, obj):
                    ids.add(obj.reminder_id)
            elif isinstance(obj, database.Goal) and obj.is_private and obj.id is not None and _newly(obj, ("is_private",)):
                ids.update(session.connection().execute(select(steps.c.reminder_id).where(steps.c.goal_id == obj.id)).scalars())
    seal_step_reminders(session, ids)


def _step_reminders_of(session: Session, goal) -> list:  # noqa: ANN001
    """The reminders of this goal's steps that no private space holds, the binned ones too."""
    from tessellate.entry.bin import including_binned

    ids = [step.reminder_id for step in session.scalars(select(database.GoalItem).where(database.GoalItem.goal_id == goal.id))]
    with including_binned(session), database.impersonate_workspace(session, ""):
        rows = list(session.scalars(select(Reminder).where(Reminder.id.in_([i for i in ids if i is not None]))))
    shut = private_space_ids(session)
    return [row for row in rows if row.workspace_id not in shut]


def make_goal_ordinary(session: Session, goal) -> None:  # noqa: ANN001
    """A goal private in its own right, made readable. In a private space it stays sealed by the space."""
    _key()
    goal.is_private = False
    session.flush()
    if not is_private_space(session, goal.workspace_id):
        _unseal_owned(session, _not_privately_noted(session, [*_with_contact_log(session, [goal]), *_step_reminders_of(session, goal)]))


def seal_rows(session: Session, rows: list) -> None:
    """These rows joined a private space, one by one rather than with it (`moving_things`)."""
    if rows:
        _seal_owned(session, _with_contact_log(session, rows))
    for space_id in {row.workspace_id for row in rows if isinstance(row, database.Conversation)}:
        _claim_folders(session, space_id)


def unseal_rows(session: Session, rows: list) -> None:
    """These rows left one: opened, less what is private in its own right."""
    if rows:
        _unseal_owned(session, _not_privately_noted(session, _with_contact_log(session, rows)))


def _not_privately_noted(session: Session, rows: list) -> list:
    """`rows` less the files of notes private in their own right (private and
    not by the space), which stay sealed with their note (L-general-643)."""
    from tessellate.core.database import impersonate_workspace

    private_contacts = {row.id for row in rows if isinstance(row, database.Contact) and row.is_private}

    private_goals = {row.id for row in rows if isinstance(row, database.Goal) and row.is_private}

    stepped = private_step_reminders(session, [row.id for row in rows if isinstance(row, Reminder)])

    def private_alone(kind: type, key: int) -> bool:
        with impersonate_workspace(session, ""):
            holder = session.get(kind, key)
        return holder is not None and bool(holder.is_private) and not holder.sealed_by_space

    def own(row) -> bool:  # noqa: ANN001
        if isinstance(row, Reminder) and row.id in stepped:
            return True
        if isinstance(row, database.Goal):
            return row.id in private_goals
        if isinstance(row, database.GoalItem):
            return row.goal_id in private_goals
        if isinstance(row, database.Contact):  # private in its own right (L-general-747): stays sealed
            return row.id in private_contacts
        if isinstance(row, database.ContactInteraction):
            return row.contact_id in private_contacts
        if isinstance(row, MediaUpload):
            return bool(row.in_private_note)  # a picture a private note still embeds (L-general-784)
        if isinstance(row, Reminder) and row.document_id is not None:  # its document's words, kept as its own (L-chat-7406)
            return private_alone(Document, row.document_id)
        return isinstance(row, (Attachment, Reminder)) and row.entry_id is not None and private_alone(Entry, row.entry_id)

    return [row for row in rows if not own(row)]


#: Gives a contact made ordinary its person back. `repo/contacts.py` sets it on import (it imports this module:
#: a cycle the other way).
RELINK_CONTACT = lambda session, contact: None  # noqa: E731


def unseal_space_members(session: Session, space_id: str) -> int:
    """"Make them ordinary": everything the space sealed, nothing else."""
    entries, documents = _members(session, space_id)
    count = sum(int(unseal_entry(session, entry)) for entry in entries)
    _unseal_owned(session, _not_privately_noted(session, _owned_rows(session, space_id)))
    private_log.show_scratch(session, space_id)
    chat_folders.release(deps.get_config(), space_id)
    return count + sum(int(unseal_document(session, document)) for document in documents)


def unseal_space_files(session: Session, space_id: str) -> int:
    """The files of a private space's own rows written back plain, and nothing
    else: its rows move out to an ordinary space that has no key to read them
    with (L-world-class-670). Its pictures are read once it commits (L-general-805)."""
    from tessellate.entry import private_files

    owned = _not_privately_noted(session, _owned_rows(session, space_id))
    private_files.read_after_commit(session, owned)
    return _seal_files(owned, False)


def _stay_private(session: Session, space_id: str, model: type) -> list[int]:
    """The space's contacts or goals, sealed by it alone, are private in their own right from here on: with neither, one
    was still sealed on disk and its next edit, or a name given to it, was written in the clear. Their ids."""
    kept = [row for row in _owned_rows(session, space_id) if isinstance(row, model) and not row.is_private]
    for row in kept:
        row.is_private = True
    session.flush()
    return [row.id for row in kept]


def open_filing(session: Session, space_id: str, moved: dict[str, list[int]] | None = None) -> None:
    """The categories and groups an ordinary space was given by a private one (`moved`, by table), or has kept from
    when it was one: written plain, for it lists and matches them with no key (L-general-4760)."""
    from tessellate.core.database import impersonate_workspace

    session.expire_all()  # moved by statement
    with impersonate_workspace(session, ""):
        for model in (database.Category, database.NoteGroup):
            rows = select(model).where(model.workspace_id == space_id)
            if moved is not None:
                rows = rows.where(model.id.in_(moved.get(model.__tablename__, [])))
            for row in session.scalars(rows):
                unseal_row(row)
    session.flush()


def forget_sealed_by_space(session: Session, space_id: str) -> tuple[list[int], list[int], list[int], list[int]]:
    """A private space deleted into an ordinary one: its notes and documents
    stay private of their own, no longer sealed by a space that is gone, so a
    later move into another private space and out cannot unseal them
    (L-world-class-842, 892), and its contacts and goals likewise. The note, document, contact and goal ids, for Undo to mark again."""
    entries, documents = _members(session, space_id)
    ids = [entry.id for entry in entries if entry.sealed_by_space]
    doc_ids = [document.id for document in documents if document.sealed_by_space]
    for row in (*entries, *documents):
        row.sealed_by_space = False
    session.flush()
    return ids, doc_ids, _stay_private(session, space_id, database.Contact), _stay_private(session, space_id, database.Goal)


def mark_sealed_by_space(session: Session, space_id: str, ids: list[int], doc_ids: list[int] | None = None, contact_ids: list[int] | None = None,
                         goal_ids: list[int] | None = None) -> None:
    """Undo of that delete: the notes, documents, contacts and goals the space had sealed are its again."""
    _end_own_privacy(session, space_id, {database.Contact: contact_ids, database.Goal: goal_ids})
    if not ids and not doc_ids:
        return
    entries, documents = _members(session, space_id)
    for entry in entries:
        if entry.id in ids and entry.is_private:
            entry.sealed_by_space = True
    for document in documents:
        if document.id in (doc_ids or []) and document.is_private:
            document.sealed_by_space = True


def _end_own_privacy(session: Session, space_id: str, taken: dict[type, list[int] | None]) -> None:
    """The space seals these again, so they are no longer private of their own."""
    if not any(taken.values()):
        return
    for row in _owned_rows(session, space_id):
        if row.id in (taken.get(type(row)) or ()):
            row.is_private = False


def keep_members_private(session: Session, space_id: str) -> None:
    """A space turned ordinary with "Keep it private": each note becomes an
    ordinary private note, its own switch again, and each contact and goal a private one. A document stays sealed."""
    entries, _documents = _members(session, space_id)
    for entry in entries:
        entry.sealed_by_space = False
    _stay_private(session, space_id, database.Contact)
    _stay_private(session, space_id, database.Goal)


def seal_if_private_space(session: Session, obj: Entry | Document) -> bool:
    """For a row just created in, or moved into, some space."""
    if not is_private_space(session, getattr(obj, "workspace_id", None)):
        return False
    session.flush()
    return seal_document(session, obj) if isinstance(obj, Document) else seal_entry(session, obj)


def leaving_ids(session: Session, target: str, ids: list[int]) -> list[int]:
    """Which of these notes sit in a private space other than `target`."""
    private = private_space_ids(session) - {target}
    if not private or not ids:
        return []
    return list(session.scalars(select(Entry.id).where(Entry.id.in_(ids), Entry.workspace_id.in_(private))))


def after_leaving(session: Session, ids: list[int], *, keep_private: bool) -> int:
    """The two-way answer for notes just moved out of a private space."""
    from tessellate.core.database import impersonate_workspace

    with impersonate_workspace(session, ""):  # they are in their new space now
        entries = session.scalars(select(Entry).where(Entry.id.in_(ids))).all()
    return sum(int(leave_private_space(session, entry, keep_private=keep_private)) for entry in entries)


def leave_private_space(session: Session, obj: Entry | Document, *, keep_private: bool) -> bool:
    """A row moved out of a private space: the two-way question's answer."""
    if keep_private:
        if isinstance(obj, Entry):
            obj.sealed_by_space = False  # now its own: a later move in or out keeps it
        return False
    return unseal_document(session, obj) if isinstance(obj, Document) else unseal_entry(session, obj)


database.JOIN_SEALER = seal_if_private_space
private_sets.switch = switch
