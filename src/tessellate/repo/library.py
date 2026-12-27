"""What the Library lists: the reads behind each kind's page (L-world-class-790).

Every function answers the rows `api/routes_library.py` turns into cards; the
route keeps the card shapes and the previews. See `repo/__init__.py` for the
rules every repository keeps.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import and_, case, func, literal, or_, select, union_all
from sqlalchemy.orm import Session

from tessellate.core import events, question_seal
from tessellate.core.database import (
    LIKE_ESCAPE,
    Attachment,
    Bookmark,
    Category,
    Conversation,
    Entry,
    MediaUpload,
    NoteGroup,
    Recording,
    Reminder,
    like_escape,
)
from tessellate.core.database_contacts import Contact
from tessellate.core.database_models_more import AuditLog, Document
from tessellate.repo import study

#: The rows the notes list holds, as a where-clause, so its page and its total
#: can never disagree about what counts as a live note.
LIVE_NOTE = (
    Entry.is_deleted == False,  # noqa: E712
    Entry.archived_at.is_(None),
    Entry.is_draft == False,  # noqa: E712
)


def chats(session: Session, pattern: str | None, limit: int) -> list[Conversation]:
    stmt = select(Conversation)
    if pattern:
        # `messages` is the turns' JSON, so this also matches a key name like
        # "role"; harmless, since every chat has one and a person searching for
        # "role" among their chats gets them all, which is what they asked.
        stmt = stmt.where(
            or_(
                Conversation.title.ilike(pattern, escape=LIKE_ESCAPE),
                Conversation.messages.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return list(
        session.scalars(
            stmt.order_by(Conversation.pinned.desc(), Conversation.updated_at.desc()).limit(limit)
        )
    )


def shelved_chats(session: Session, limit: int) -> list[Conversation]:
    return session.scalars(
        select(Conversation)
        .where(Conversation.archived_at.is_not(None))
        .order_by(Conversation.archived_at.desc())
        .limit(limit)
    ).all()


def totals(session: Session) -> tuple[int, int, dict[str, int], int, int]:
    """How many live notes and chats there are, how many documents of each file type, how many of those are study sets
    and how many public meeting notes, in one read. `json_valid` first: SQLite's `json_extract` raises on properties that are not JSON."""
    set_kind = case((func.json_valid(Document.properties) == 1, func.json_extract(Document.properties, "$.study.kind")))
    parts = (
        select(literal("note").label("kind"), literal("").label("type"), func.count(Entry.id).label("n")).where(*LIVE_NOTE, Entry.is_board == False),  # noqa: E712
        select(literal("chat").label("kind"), literal("").label("type"), func.count(Conversation.id).label("n")),
        select(literal("document").label("kind"), Document.file_type.label("type"), func.count(Document.id).label("n")).group_by(Document.file_type),
        select(literal("study").label("kind"), literal("").label("type"), func.count(Document.id).label("n")).where(set_kind.in_(study.SET_KINDS)),
        select(literal("meeting").label("kind"), literal("").label("type"), func.count(Entry.id).label("n")).where(*MEETING_NOTE),
    )
    # Each part is a subquery, so the space and bin rules on its table still reach it.
    rows = session.execute(union_all(*(part.subquery().select() for part in parts))).all()
    found = {kind: n for kind, _, n in rows if kind != "document"}
    return found["note"], found["chat"], {file_type: n for kind, file_type, n in rows if kind == "document"}, found["study"], found["meeting"]


def attached_files(session: Session, limit: int, also_ids: Iterable[int] = ()) -> list:
    """Each attachment with its note; never a deleted or private note's.

    One read for the Files kind and the pictures: the newest `limit` of each (a
    window per image/non-image partition, so a shelf of PDFs cannot push every
    picture off the page), plus any of `also_ids` a search found.
    """
    is_image = Attachment.mime.like("image/%")
    live = and_(
        Entry.is_deleted == False,  # noqa: E712
        # An attachment on a private note is as private as the note. The
        # Library is a browsing surface and would otherwise be the one
        # place a locked-away note's contents show up in plain sight.
        Entry.is_private == False,  # noqa: E712
    )
    ranked = (
        select(
            Attachment.id.label("aid"),
            func.row_number().over(partition_by=is_image, order_by=Attachment.created_at.desc()).label("rn"),
        )
        .join(Entry, Attachment.entry_id == Entry.id)
        .where(live)
        .subquery()
    )
    wanted = [ranked.c.rn <= limit]
    ids = list(also_ids)
    if ids:
        wanted.append(Attachment.id.in_(ids))
    return session.execute(
        select(Attachment, Entry)
        .join(Entry, Attachment.entry_id == Entry.id)
        .join(ranked, ranked.c.aid == Attachment.id)
        .where(or_(*wanted))
        .order_by(Attachment.created_at.desc())
    ).all()


def binned_note_count(session: Session) -> int:
    return session.scalar(select(func.count(Entry.id)).where(Entry.is_deleted.is_(True))) or 0


def binned_note_ids(session: Session) -> list[int]:
    return list(session.scalars(select(Entry.id).where(Entry.is_deleted.is_(True)).order_by(Entry.id)))


def binned_notes(session: Session, limit: int, q: str = "") -> list[Entry]:
    """The notes in the bin, last deleted first. The words of a private one are sealed, so a search never matches it."""
    rows = select(Entry).where(Entry.is_deleted.is_(True))
    if q:
        rows = rows.where(Entry.is_private.is_(False), Entry.content.ilike(f"%{like_escape(q)}%", escape=LIKE_ESCAPE))
    return session.scalars(rows.order_by(func.coalesce(Entry.deleted_at, Entry.created_at).desc(), Entry.id.desc()).limit(limit)).all()


def first_images(session: Session, entry_ids: list[int]) -> list:
    """`(entry_id, attachment_id)` of every image attachment of these notes, oldest first."""
    return session.execute(
        select(Attachment.entry_id, Attachment.id)
        .where(Attachment.entry_id.in_(entry_ids), Attachment.mime.like("image/%"))
        .order_by(Attachment.created_at.asc())
    ).all()


def shelved_notes(session: Session, limit: int) -> list[Entry]:
    return session.scalars(
        select(Entry)
        .where(
            Entry.archived_at.is_not(None),
            Entry.is_deleted == False,  # noqa: E712
            Entry.is_private == False,  # noqa: E712
        )
        .order_by(Entry.archived_at.desc())
        .limit(limit)
    ).all()


def notes(session: Session, pattern: str | None, limit: int) -> list:
    """`(entry, category name)`, pinned first. A search matches before the page
    is cut, so it reaches a note older than the newest `limit` (INBOX 424).
    Never a private note: its content is ciphertext, and a match on it would
    say something about what the encryption is hiding."""
    return session.execute(
        select(Entry, Category.name)
        .outerjoin(Category, Entry.category_id == Category.id)
        # A draft is unfinished by definition: the Notes tab's own browse list
        # keeps every draft out of "All notes" and every category filter, and
        # so must this one.
        .where(*LIVE_NOTE)
        .where(
            *(
                (Entry.is_private == False, Entry.content.ilike(pattern, escape=LIKE_ESCAPE))  # noqa: E712
                if pattern
                else ()
            )
        )
        .order_by(Entry.pinned.desc(), Entry.created_at.desc())
        .limit(limit)
    ).all()


#: A note tagged `meeting`: what the Library's Meetings chip and the Notes rail both count.
MEETING_NOTE = (*LIVE_NOTE, Entry.is_board == False, Entry.is_private == False, Entry.tags.contains('"meeting"'))  # noqa: E712


def _private_meetings(session: Session) -> list[int]:
    """The private meeting notes, for while the vault is open: their tags are sealed, so the database cannot match them."""
    rows = session.execute(select(Entry.id, Entry.tags).where(*LIVE_NOTE, Entry.is_board == False, Entry.is_private == True))  # noqa: E712
    return [entry_id for entry_id, tags in rows if '"meeting"' in (tags or "")]


def meeting_notes(session: Session, limit: int, *, private: bool) -> list:
    """`(entry, category name)` of the newest meeting notes, however old; the private ones only while they are open."""
    which = or_(and_(*MEETING_NOTE), Entry.id.in_(_private_meetings(session))) if private else and_(*MEETING_NOTE)
    return session.execute(
        select(Entry, Category.name)
        .outerjoin(Category, Entry.category_id == Category.id)
        .where(which)
        .order_by(Entry.created_at.desc())
        .limit(limit)
    ).all()


def meeting_total(session: Session, public: int, *, private: bool) -> int:
    """Every meeting note: the `public` ones `totals` counted, and the private ones while the vault is open."""
    return public + (len(_private_meetings(session)) if private else 0)


def notes_with_marks(session: Session, limit: int) -> list[Entry]:
    """Live, public notes whose text holds a `==mark==`, newest first."""
    return session.execute(
        select(Entry)
        .where(
            *LIVE_NOTE,
            Entry.is_board == False,  # noqa: E712
            Entry.is_private == False,  # noqa: E712
            Entry.content.contains("=="),
        )
        .order_by(Entry.created_at.desc())
        .limit(limit)
    ).scalars()


def drafts(session: Session, limit: int) -> list:
    """`(entry, category name)` of every unarchived draft."""
    return session.execute(
        select(Entry, Category.name)
        .outerjoin(Category, Entry.category_id == Category.id)
        .where(
            Entry.is_deleted == False,  # noqa: E712
            Entry.archived_at.is_(None),
            Entry.is_draft == True,  # noqa: E712
        )
        .order_by(Entry.created_at.desc())
        .limit(limit)
    ).all()


#: The other logged kinds that live in a space, by `AuditLog.entity_type`.
_SPACED_KINDS = {
    "bookmark": Bookmark,
    "category": Category,
    "contact": Contact,
    "conversation": Conversation,
    "document": Document,
    "group": NoteGroup,
    "recording": Recording,
    "reminder": Reminder,
}


def _in_another_space(session: Session) -> list:
    """Activity rows about an item whose space this read does not show.

    Asked of the tables, not the models: the space and bin hooks would narrow
    the very rows being looked for. An item that is gone for good has no space
    left, so its row stays."""
    workspace = session.info.get("workspace_id")
    sealed = session.info.get("sealed_workspaces")
    hidden = session.info.get("hidden_workspaces") if workspace == "all" else None
    rows = []
    for kind, model in _SPACED_KINDS.items():
        space = model.__table__.c.workspace_id
        out = [space.in_(ids) for ids in (sealed, hidden) if ids]
        if workspace and workspace != "all":
            out.append(space != workspace)
        if out:
            ids = select(model.__table__.c.id).where(or_(*out))
            rows.append(and_(AuditLog.entity_type == kind, AuditLog.entity_id.in_(ids)))
    return rows


def activity(session: Session, q: str, limit: int) -> list:
    """The audit log's rows, columns only, narrowed to the session's space.

    A row about an item follows that item's space, the way the space hook
    narrows every other read; a row about anything else is the notebook's and
    shows in every space."""
    query = (
        select(
            AuditLog.id,
            AuditLog.action,
            AuditLog.entity_type,
            AuditLog.entity_id,
            AuditLog.detail,
            AuditLog.created_at,
        )
        # The bookkeeping events (a version snapshotted before an edit, the
        # dates re-resolved because the text changed) always accompany the
        # edit that caused them, so a feed that shows both says everything
        # twice and buries the half a person recognises.
        .where(AuditLog.action.notin_(sorted(events.QUIET_ACTIONS)))
    )
    workspace = session.info.get("workspace_id")
    scoped = bool(
        (workspace and workspace != "all")
        or session.info.get("hidden_workspaces")
        or session.info.get("sealed_workspaces")
    )
    if q or scoped:
        query = query.outerjoin(
            Entry, and_(AuditLog.entity_type == "entry", Entry.id == AuditLog.entity_id)
        )
    if scoped:
        query = query.where(or_(AuditLog.entity_type != "entry", Entry.id.is_not(None)))
        if elsewhere := _in_another_space(session):
            query = query.where(~or_(*elsewhere))
    if q:
        # A note's own events carry no sentence (its words are the note), so
        # a row about a note matches on the note's text as well.
        pattern = f"%{like_escape(q)}%"
        query = query.where(
            or_(
                and_(AuditLog.detail.ilike(pattern, escape=LIKE_ESCAPE), _plain_words(session)),
                AuditLog.id.in_(_sealed_questions_matching(session, q)),
                Entry.content.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return session.execute(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    ).all()


_QUESTIONS = sorted(question_seal.QUESTION_ACTIONS)


def _plain_words(session: Session):  # noqa: ANN202
    """The rows whose stored `detail` is words a search may match: never
    ciphertext, never the question placeholder, and no question at all while
    it is hidden from this caller (an older plain one included, L-general-804)."""
    sealed = question_seal.sealed(AuditLog.detail)
    question = AuditLog.action.in_(_QUESTIONS)
    if question_seal.hiding(session):
        return and_(~sealed, ~question)
    return and_(~sealed, ~and_(question, AuditLog.detail == question_seal.QUESTION_HIDDEN))


def _sealed_questions_matching(session: Session, q: str) -> list[int]:
    """Sealed questions match in Python, decrypted by the column on load,
    the newest `SEARCH_CAP` of them (L-general-637); none while locked."""
    if question_seal.hiding(session):
        return []
    rows = session.execute(
        select(AuditLog.id, AuditLog.detail)
        .where(AuditLog.action.in_(_QUESTIONS), question_seal.sealed(AuditLog.detail))
        .order_by(AuditLog.id.desc())
        .limit(question_seal.SEARCH_CAP)
    ).all()
    return [row_id for row_id, detail in rows if question_seal.matches(detail, q)]


def found_media(session: Session, ids: list[int] | None, limit: int, suffixes: frozenset[str], *, having: bool) -> list[MediaUpload]:
    """Library uploads that are not board-only, newest first; `ids` narrows to what a search found. Only those whose
    name ends in one of `suffixes`, or with `having` off only the others: each half has its own `limit`, so two
    hundred pictures leave the PDFs their places."""
    stmt = select(MediaUpload).where(MediaUpload.board_only == False).order_by(MediaUpload.created_at.desc())  # noqa: E712
    if ids is not None:
        stmt = stmt.where(MediaUpload.id.in_(ids or [0]))
    named = or_(*(MediaUpload.filename.iendswith(suffix, autoescape=True) for suffix in sorted(suffixes)))
    return list(session.scalars(stmt.where(named if having else ~named).limit(limit)))


def recordings_by_ids(session: Session, ids: list[int] | None, limit: int) -> list[Recording]:
    """The recordings among `ids`, or with None the newest `limit`."""
    stmt = select(Recording).order_by(Recording.created_at.desc()).limit(limit)
    if ids is not None:
        stmt = stmt.where(Recording.id.in_(ids))
    return list(session.scalars(stmt))


def boards_by_ids(session: Session, ids: set[int]) -> list[Entry]:
    """Live, non-private boards and maps among `ids`."""
    return list(
        session.scalars(
            select(Entry).where(Entry.id.in_(ids), Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == True)  # noqa: E712
        )
    )
