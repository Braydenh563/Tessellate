"""What the Library lists: the reads behind each kind's page (L-world-class-790).

Every function answers the rows `api/routes_library.py` turns into cards; the
route keeps the card shapes and the previews. See `repo/__init__.py` for the
rules every repository keeps.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import Select, and_, case, func, literal, or_, select, union_all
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


Among = Callable[[Select, type], Select]


def _every(statement: Select, model: type) -> Select:
    """The whole of a kind: what a list shows when nothing was looked for."""
    return statement


def chats(session: Session, limit: int, among: Among = _every) -> list[Conversation]:
    stmt = among(select(Conversation), Conversation)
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


def totals(session: Session, among: Among = _every) -> tuple[int, int, dict[str, int], int, int]:
    """How many live notes and chats there are, how many documents of each file type, how many of those are study sets
    and how many public meeting notes, in one read; of the ones `among` keeps, for a search.
    `json_valid` first: SQLite's `json_extract` raises on properties that are not JSON."""
    set_kind = case((func.json_valid(Document.properties) == 1, func.json_extract(Document.properties, "$.study.kind")))
    parts = (
        among(select(literal("note").label("kind"), literal("").label("type"), func.count(Entry.id).label("n")).where(*LIVE_NOTE, Entry.is_board == False), Entry),  # noqa: E712
        among(select(literal("chat").label("kind"), literal("").label("type"), func.count(Conversation.id).label("n")), Conversation),
        among(select(literal("document").label("kind"), Document.file_type.label("type"), func.count(Document.id).label("n")).group_by(Document.file_type), Document),
        among(select(literal("study").label("kind"), literal("").label("type"), func.count(Document.id).label("n")).where(set_kind.in_(study.SET_KINDS)), Document),
        among(select(literal("meeting").label("kind"), literal("").label("type"), func.count(Entry.id).label("n")).where(*MEETING_NOTE), Entry),
    )
    # Each part is a subquery, so the space and bin rules on its table still reach it.
    rows = session.execute(union_all(*(part.subquery().select() for part in parts))).all()
    found = {kind: n for kind, _, n in rows if kind != "document"}
    return found["note"], found["chat"], {file_type: n for kind, file_type, n in rows if kind == "document"}, found["study"], found["meeting"]


def attached_files(session: Session, limit: int, among: Among = _every) -> list:
    """Each attachment with its note; never a deleted or private note's.

    One read for the Files kind and the pictures: the newest `limit` of each (a
    window per image/non-image partition, so a shelf of PDFs cannot push every
    picture off the page), of the ones `among` keeps.
    """
    is_image = Attachment.mime.like("image/%")
    live = and_(
        Entry.is_deleted == False,  # noqa: E712
        # An attachment on a private note is as private as the note. The
        # Library is a browsing surface and would otherwise be the one
        # place a locked-away note's contents show up in plain sight.
        Entry.is_private == False,  # noqa: E712
    )
    ranked = among(
        select(
            Attachment.id.label("aid"),
            func.row_number().over(partition_by=is_image, order_by=Attachment.created_at.desc()).label("rn"),
        )
        .join(Entry, Attachment.entry_id == Entry.id)
        .where(live),
        Attachment,
    ).subquery()
    return session.execute(
        select(Attachment, Entry)
        .join(Entry, Attachment.entry_id == Entry.id)
        .join(ranked, ranked.c.aid == Attachment.id)
        .where(ranked.c.rn <= limit)
        .order_by(Attachment.created_at.desc())
    ).all()


def binned_note_count(session: Session) -> int:
    return session.scalar(select(func.count(Entry.id)).where(Entry.is_deleted.is_(True))) or 0


def binned_note_ids(session: Session) -> list[int]:
    return list(session.scalars(select(Entry.id).where(Entry.is_deleted.is_(True)).order_by(Entry.id)))


def binned_notes(session: Session, limit: int | None, open_text: bool = False) -> list[Entry]:
    """The notes in the bin, last deleted first; `open_text`: the ones whose words can be read (a private one's are sealed)."""
    rows = select(Entry).where(Entry.is_deleted.is_(True))
    if open_text:
        rows = rows.where(Entry.is_private.is_(False))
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


def notes(session: Session, limit: int, among: Among = _every, *, open_text: bool = False) -> list:
    """`(entry, category name)`, pinned first. A search matches before the page
    is cut, so it reaches a note older than the newest `limit` (INBOX 424).
    `open_text`: never a private note, for a search: a match on one would
    say something about what the encryption is hiding."""
    found = (
        select(Entry, Category.name)
        .outerjoin(Category, Entry.category_id == Category.id)
        # A draft is unfinished by definition: the Notes tab's own browse list
        # keeps every draft out of "All notes" and every category filter, and
        # so must this one.
        .where(*LIVE_NOTE, *((Entry.is_private == False,) if open_text else ()))  # noqa: E712
        .order_by(Entry.pinned.desc(), Entry.created_at.desc())
    )
    return session.execute(among(found, Entry).limit(limit)).all()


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


#: How many of a search's words a row of the record must say: each is a clause of its own and a read of the sealed
#: questions, and SQLite takes only so many. A sentence that says these is the one looked for.
ACTIVITY_WORDS = 20


def activity(session: Session, words: list[str], limit: int) -> list:
    """The audit log's rows, columns only, narrowed to the session's space.

    A row about an item follows that item's space, the way the space hook
    narrows every other read; a row about anything else is the notebook's and
    shows in every space. `words`: only the rows that say every one of them."""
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
    if words or scoped:
        query = query.outerjoin(
            Entry, and_(AuditLog.entity_type == "entry", Entry.id == AuditLog.entity_id)
        )
    if scoped:
        query = query.where(or_(AuditLog.entity_type != "entry", Entry.id.is_not(None)))
        if elsewhere := _in_another_space(session):
            query = query.where(~or_(*elsewhere))
    for word in words[:ACTIVITY_WORDS]:
        # A note's own events carry no sentence (its words are the note), so
        # a row about a note matches on the note's text as well.
        pattern = f"%{like_escape(word)}%"
        query = query.where(
            or_(
                and_(AuditLog.detail.ilike(pattern, escape=LIKE_ESCAPE), _plain_words(session)),
                AuditLog.id.in_(_sealed_questions_matching(session, word)),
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


def found_media(session: Session, limit: int, suffixes: frozenset[str], *, having: bool, among: Among = _every) -> list[MediaUpload]:
    """Library uploads that are not board-only, newest first. Only those whose
    name ends in one of `suffixes`, or with `having` off only the others: each half has its own `limit`, so two
    hundred pictures leave the PDFs their places."""
    stmt = among(select(MediaUpload).where(MediaUpload.board_only == False), MediaUpload)  # noqa: E712
    named = or_(*(MediaUpload.filename.iendswith(suffix, autoescape=True) for suffix in sorted(suffixes)))
    return list(session.scalars(stmt.where(named if having else ~named).order_by(MediaUpload.created_at.desc()).limit(limit)))


def recordings(session: Session, limit: int, among: Among = _every) -> list[Recording]:
    """The newest `limit` recordings."""
    return list(session.scalars(among(select(Recording), Recording).order_by(Recording.created_at.desc()).limit(limit)))
