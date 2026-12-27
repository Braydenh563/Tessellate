"""The sources and rows for the kinds that were once filed under another: diagrams and code files
(documents), pictures (files), snippets and goals (L-general-177 to 179). Split out of `index.py`
(the file size bar, LEDGER L624); `index` calls `register_kinds` while it registers the rest, and
imports it at the top; both read `index_core`, so there is no cycle."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from tessellate.core.picture_kinds import PICTURES
from tessellate.search import index_core as _ix
from tessellate.search import filed_rows, index_store
from tessellate.search.index_core import (
    SLOT_STRIDE,
    Row,
    Source,
    _in_private_space,
    _table_missing,
    _written,
    logger,
    register,
)


def _document_kind(file_type: str | None) -> str:
    """`diagram` for a Mermaid document, `code` for a file of a language, else `document`.

    The Code group of `filetypes`, not `is_code`, which also counts plain text and data
    files: the Library draws those by their lines, but a text file is not code to find."""
    from tessellate.core import filetypes

    if (file_type or "md") == "mmd":
        return "diagram"
    return "code" if filetypes.get(file_type).group == "Code" else "document"


def _document_row(doc, want: str = "document") -> Row | None:  # noqa: ANN001
    #: A binned document is out of search until it is restored (5 item 10),
    #: and a private one (INBOX 1727) never is in, as a private note is not.
    if doc is None or getattr(doc, "deleted_at", None) is not None or getattr(doc, "is_private", False):
        return None
    if _document_kind(getattr(doc, "file_type", "")) != want:
        return None
    flags = ["archived"] if getattr(doc, "archived_at", None) else []
    return Row(
        title=doc.title or "",
        body=_with_properties(doc.content or "", doc),
        tags=filed_rows.words(_type_words(getattr(doc, "file_type", "") or "", want), doc),
        space=getattr(doc, "workspace_id", "default") or "default",
        flags=" ".join(flags),
        written=_written(getattr(doc, "created_at", None)),
    )


def _with_properties(body: str, obj) -> str:  # noqa: ANN001
    """The words with what its owner's properties say after them."""
    lines = filed_rows.property_lines(obj)
    return f"{body}\n{lines}" if body and lines else body or lines


def _type_words(file_type: str, want: str) -> str:
    """The type, and for a code file its language's name too: "python" finds .py files (L-documents-226)."""
    from tessellate.core import filetypes

    return f"{file_type} {filetypes.get(file_type).label}" if want == "code" else file_type


def _is_image(mime: str | None) -> bool:
    return (mime or "").lower().startswith("image/")


def _attachment_row(att, want: str = "file") -> Row | None:  # noqa: ANN001
    """A file attached to a note: its name and whatever it says.

    The caption, the OCR text and the vision reading are one body rather than
    three columns: a person searching for a word in a scanned page does not
    know or care which extractor found it, and B3's promise is that the file's
    *text* is findable.
    """
    if att is None or _is_image(att.mime) != (want == "image"):
        return None
    from tessellate.core import readings
    from tessellate.core.database import Entry

    # SEC-A2: a private note's files are never indexed, as the note is not.
    owner = object_session(att)
    if owner is not None and getattr(owner.get(Entry, att.entry_id), "is_private", False):
        return None
    if _in_private_space(att):
        return None
    return Row(
        title=att.filename or "",
        # Every reading, pages included (F10, `core/readings.text_of`).
        body=_with_properties(readings.text_of(att, "attachment"), att),
        tags=filed_rows.words(getattr(att, "mime", "") or "", att),
        space=getattr(att, "workspace_id", "default") or "default",
        written=_written(getattr(att, "created_at", None)),
    )


def _media_is_image(filename: str | None) -> bool:
    """An upload is a picture by its file's extension: `MediaUpload` stores no MIME."""
    return "." in (filename or "") and "." + (filename or "").rsplit(".", 1)[-1].lower() in PICTURES


def _media_row(media, want: str = "file") -> Row | None:  # noqa: ANN001
    #: A picture only a board uses is not searchable until Save to Library (K18);
    #: one a private note embeds is not indexed, as the note is not (L-general-784).
    if media is None or getattr(media, "board_only", False) or getattr(media, "in_private_note", False):
        return None
    if _in_private_space(media):
        return None
    if _media_is_image(getattr(media, "filename", "")) != (want == "image"):
        return None
    from tessellate.core import readings

    return Row(
        title=getattr(media, "original_name", "") or "",
        # Every reading (F10): the vision model's reading of an upload, and
        # its pages, were the two the search could not find words in.
        body=_with_properties(readings.text_of(media, "upload"), media),
        tags=filed_rows.words("", media),
        space=getattr(media, "workspace_id", "default") or "default",
        written=_written(getattr(media, "created_at", None)),
    )


def goals_touched_by_items(session: Session, done: set[tuple[str, int]]) -> list[tuple[Source, int, Row | None]]:
    """The goal rows a goal item's write changed: the items' lines are part of the goal's
    row (`_goal_row`), so an item added, ticked or removed re-reads its goal."""
    from tessellate.core.database import Goal, GoalItem

    owners = {int(obj.goal_id) for obj in [*session.new, *session.deleted, *session.dirty] if isinstance(obj, GoalItem) and obj.goal_id is not None}
    out: list[tuple[Source, int, Row | None]] = []
    source = _ix._SOURCES["goals"]
    with session.no_autoflush:
        for owner in sorted(owners):
            goal = session.get(Goal, owner)
            if goal is None or ("goals", owner) in done:
                continue
            try:
                out.append((source, owner, source.read(goal)))
            except Exception:  # noqa: BLE001  # see `_index_on_flush`
                logger.warning("could not index goals %s", owner, exc_info=True)
    return out


def reconcile_split_kinds(session: Session) -> bool:
    """Take a document, picture or file row out of the slot it was written under before
    diagrams, code files and images were kinds of their own. Run before `reconcile_sources`,
    which then fills the new slots. Ids and types only (no content is read), and a second
    startup finds nothing to delete."""
    if _table_missing(session):
        return False
    from tessellate.core.database import Attachment, Document, MediaUpload

    moved: dict[str, list[int]] = {
        "documents": [i for i, file_type in session.execute(select(Document.id, Document.file_type)) if _document_kind(file_type) != "document"],
        "attachments": [i for i, mime in session.execute(select(Attachment.id, Attachment.mime)) if _is_image(mime)],
        "media": [i for i, name in session.execute(select(MediaUpload.id, MediaUpload.filename)) if _media_is_image(name)],
    }
    connection = session.connection()
    removed = 0
    for name, ids in moved.items():
        slot = _ix._SOURCES[name].slot
        for start in range(0, len(ids), 500):
            chunk = [slot * SLOT_STRIDE + int(ref_id) for ref_id in ids[start : start + 500]]
            removed += index_store.delete(connection, chunk)
    return removed > 0



def _snippet_row(item) -> Row | None:  # noqa: ANN001
    """A saved code snippet: its name, its language and its code (the code editor's library)."""
    if item is None or item.kind != "snippet" or getattr(item, "deleted_at", None) is not None:
        return None
    payload = item.payload if isinstance(item.payload, dict) else {}
    tags = [str(tag) for tag in (item.tags or [])]
    return Row(
        title=item.name or "",
        body=str(payload.get("code") or ""),
        tags=" ".join(part for part in (str(payload.get("language") or ""), *tags) if part),
        flags="pinned" if getattr(item, "favourite", False) else "",
        written=_written(getattr(item, "created_at", None)),
    )


def _goal_row(goal) -> Row | None:  # noqa: ANN001
    """A goal or a list: its title and its items' lines. Raw SQL for the items, as
    `_board_words` does: this runs inside a flush."""
    #: Sealed, or private of its own: neither is indexed, open or not.
    if goal is None or any((getattr(goal, "deleted_at", None), getattr(goal, "is_private", False), _in_private_space(goal))):
        return None
    session = object_session(goal)
    lines: list[str] = []
    if session is not None and getattr(goal, "id", None) is not None and not _table_missing(session):
        lines = [
            str(line or "").strip()
            for (line,) in session.connection().exec_driver_sql(
                "SELECT text FROM goal_items WHERE goal_id = ? ORDER BY id", (int(goal.id),)
            ).all()
        ]
    return Row(
        title=goal.title or "",
        body="\n".join(line for line in lines if line),
        tags=getattr(goal, "term", "") or "",
        flags="done" if getattr(goal, "done_at", None) else "open",
        written=_written(getattr(goal, "created_at", None)),
        #: "" is a goal in no space: every space's search finds it (`engine`).
        space=getattr(goal, "workspace_id", None) or "",
    )


def register_kinds() -> None:
    """Register the six sources this module owns."""
    from tessellate.core.database import Attachment, BoardLibraryItem, Document, Goal, MediaUpload

    for name, kind, slot in (("diagrams", "diagram", 12), ("code_files", "code", 13)):
        register(
            Source(
                name=name,
                kind=kind,
                slot=slot,
                model=Document,
                read=lambda obj, kind=kind: _document_row(obj, want=kind),
                scan=lambda session, kind=kind: (
                    (doc.id, _document_row(doc, want=kind)) for doc in session.scalars(select(Document))
                ),
            )
        )
    register(
        Source(
            name="attachment_images",
            kind="image",
            slot=14,
            model=Attachment,
            read=lambda obj: _attachment_row(obj, want="image"),
            scan=lambda session: (
                (att.id, _attachment_row(att, want="image")) for att in session.scalars(select(Attachment))
            ),
        )
    )
    register(
        Source(
            name="media_images",
            kind="image",
            slot=15,
            model=MediaUpload,
            read=lambda obj: _media_row(obj, want="image"),
            scan=lambda session: (
                (media.id, _media_row(media, want="image")) for media in session.scalars(select(MediaUpload))
            ),
        )
    )
    register(
        Source(
            name="snippets",
            kind="code",
            slot=16,
            model=BoardLibraryItem,
            read=_snippet_row,
            scan=lambda session: (
                (item.id, _snippet_row(item)) for item in session.scalars(select(BoardLibraryItem).where(BoardLibraryItem.kind == "snippet"))
            ),
        )
    )
    register(
        Source(
            name="goals",
            kind="goal",
            slot=17,
            model=Goal,
            read=_goal_row,
            scan=lambda session: ((goal.id, _goal_row(goal)) for goal in session.scalars(select(Goal))),
        )
    )
