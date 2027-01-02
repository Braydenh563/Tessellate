"""The rows an import made, for its Undo and Redo (`api/import_undo.py`) and for one carried on after a restart
(`api/import_resume.py`): read past the space the page is in, the bin's too. Nothing here commits."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import delete, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from tessellate.core.database import Bookmark, Category, Conversation, Document, DocumentBookmark, DocumentLink, Entry, EntryBookmark, EntryCategory, EntryLink
from tessellate.core.database import EntryRevision, Filed, MediaUpload, Recording, Reminder, Space, WhiteboardNode, WhiteboardObject, WhiteboardSketch
from tessellate.entry.bin import including_binned

_AT_ONCE = 500
#: The kinds with a bin of their own, by the report's name for them: `{kind: its name in the bin}`.
BINNED = {"documents": "document", "recordings": "recording", "bookmarks": "bookmark", "reminders": "reminder"}
OTHERS = {"documents": Document, "recordings": Recording, "bookmarks": Bookmark, "reminders": Reminder, "media": MediaUpload, "chats": Conversation}
KINDS = {"notes": Entry, "updated": Entry} | OTHERS | {"categories": Category}


@contextmanager
def every_space(session: Session) -> Iterator[None]:
    """An import can fill several spaces, and its report opens from any: read past the one the page is in. A locked
    private space stays shut."""
    space = session.info.pop("workspace_id", None)
    try:
        yield
    finally:
        if space is not None:
            session.info["workspace_id"] = space


def by_id(session: Session, kind: str, ids: list[int]) -> list:
    """The rows of these ids, the bin's too."""
    model = KINDS[kind]
    with including_binned(session):
        return [row for at in range(0, len(ids), _AT_ONCE) for row in session.scalars(select(model).where(model.id.in_(ids[at : at + _AT_ONCE])))]



def live(session: Session, kind: str, ids: list[int]) -> list:
    """Those of them that are not in the bin."""
    return [row for row in by_id(session, kind, ids) if not (row.is_deleted if isinstance(row, Entry) else getattr(row, "deleted_at", None))]


def staying(session: Session, made: dict[str, list], changed: dict[str, set[int]]) -> dict[str, set[int]]:
    """What a person changed, and what each is made of: the notes on a board, a note's reminders, documents, links and recording, a
    page's links, and the page or note each is under (binning a page takes its sub-pages with it)."""
    stay = {kind: set(ids) for kind, ids in changed.items()}

    def also(kind: str, wanted: InstrumentedAttribute, of: InstrumentedAttribute, holders: str) -> None:
        ids = sorted(stay[holders])
        for at in range(0, len(ids), _AT_ONCE):
            stay[kind] |= set(session.scalars(select(wanted).where(of.in_(ids[at : at + _AT_ONCE]))))

    also("notes", WhiteboardNode.entry_id, WhiteboardNode.board_id, "notes")
    for kind in ("notes", "documents"):
        if kind == "documents":
            also(kind, DocumentLink.document_id, DocumentLink.entry_id, "notes")
        parents = {row.id: row.parent_id for row in by_id(session, kind, made[kind])}
        for row_id in list(stay[kind]):
            while (row_id := parents.get(row_id)) and row_id not in stay[kind]:
                stay[kind].add(row_id)
    also("reminders", Reminder.id, Reminder.entry_id, "notes")
    also("reminders", Reminder.id, Reminder.document_id, "documents")
    also("recordings", Recording.id, Recording.entry_id, "notes")
    also("bookmarks", EntryBookmark.bookmark_id, EntryBookmark.entry_id, "notes")
    also("bookmarks", DocumentBookmark.bookmark_id, DocumentBookmark.document_id, "documents")
    return {kind: ids if kind == "updated" else ids & set(made[kind]) for kind, ids in stay.items()}


def category_holds(session: Session, category_id: int) -> bool:
    """Whether anything live is filed under it, a note that is also in it included."""
    if session.scalar(select(func.count()).select_from(EntryCategory).join(Entry, Entry.id == EntryCategory.entry_id)
                      .where(EntryCategory.category_id == category_id, Entry.is_deleted.is_(False))):
        return True
    if session.scalar(select(func.count()).select_from(Entry).where(Entry.category_id == category_id, Entry.is_deleted.is_(False))):
        return True
    return any(session.scalar(select(func.count()).select_from(model).where(model.category_id == category_id)) for model in Filed.__subclasses__())


def pointed_at(session: Session, notes: list[int]) -> set[int]:
    """Of these, the ones a note outside them links to."""
    mine = set(notes)
    return {target for at in range(0, len(notes), _AT_ONCE)
            for source, target in session.execute(select(EntryLink.source_entry_id, EntryLink.target_entry_id)
                                                  .where(EntryLink.target_entry_id.in_(notes[at : at + _AT_ONCE])))
            if source not in mine}


def media_called(session: Session, stored: list[str]) -> list[int]:
    """The files with these stored names."""
    return [row_id for at in range(0, len(stored), _AT_ONCE)
            for row_id in session.scalars(select(MediaUpload.id).where(MediaUpload.filename.in_(stored[at : at + _AT_ONCE])))]


def own_reminder(row: object, changed: dict[str, set[int]]) -> bool:
    """Whether it is a reminder of a note or a document that is counted itself."""
    return isinstance(row, Reminder) and (row.entry_id in changed["notes"] or row.document_id in changed["documents"])


def revision(session: Session, version: int) -> EntryRevision | None:
    return session.get(EntryRevision, version)


def newest_revision(session: Session, entry_id: int) -> int | None:
    return session.scalar(select(func.max(EntryRevision.id)).where(EntryRevision.entry_id == entry_id))


def category(session: Session, category_id: int) -> Category | None:
    return session.get(Category, category_id)


def category_called(session: Session, name: str, space: int | None) -> Category | None:
    return session.scalar(select(Category).where(Category.name == name, Category.workspace_id == space))


def notes_under(session: Session, category_id: int) -> list[int]:
    """The notes in a category, the bin's too."""
    with including_binned(session):
        return list(session.scalars(select(Entry.id).where(Entry.category_id == category_id)))


def refile_upload(session: Session, upload_id: int, category_id: int) -> None:
    session.get(MediaUpload, upload_id).category_id = category_id


def put_row(session: Session, row: Category | Conversation) -> None:
    """A row the Undo took out, in its table again."""
    session.add(row)
    session.flush()


def space(session: Session, space_id: int) -> Space | None:
    return session.get(Space, space_id)


def listed_media(session: Session, ids: list[int]) -> int:
    """How many of these files the Library lists: not a board's own."""
    return len(session.scalars(select(MediaUpload.id).where(MediaUpload.id.in_(ids), MediaUpload.board_only.is_(False))).all())


def cleared_board(session: Session, board_id: int) -> Entry:
    """A board the app was closed on half way through, with nothing on it: it is drawn again."""
    for model in (WhiteboardNode, WhiteboardObject, WhiteboardSketch):
        session.execute(delete(model).where(model.board_id == board_id))
    return session.get_one(Entry, board_id)
