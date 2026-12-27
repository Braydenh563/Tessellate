"""Library uploads (`MediaUpload` rows): the reads the chat's attach paths share and the media routes' writes, so routers stay ORM-free."""
from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from tessellate.core import undo_bin
from tessellate.core.database import Attachment, Entry, MediaUpload
from tessellate.entry import holds


def get(session: Session, upload_id: int) -> MediaUpload | None:
    return session.get(MediaUpload, upload_id)


def by_ids(session: Session, ids: Iterable[int]) -> list[MediaUpload]:
    ids = list(ids)
    return session.query(MediaUpload).filter(MediaUpload.id.in_(ids)).all() if ids else []


def library_page(session: Session, limit: int, offset: int) -> tuple[int, list[MediaUpload]]:
    """The Library's count and one page, newest first. A picture that lives only on a board (K18) is not listed;
    the id breaks a tie on `created_at` so a page boundary never hides a row."""
    total = session.scalar(select(func.count(MediaUpload.id)).where(MediaUpload.board_only.is_(False))) or 0
    rows = (
        session.query(MediaUpload)
        .filter(MediaUpload.board_only.is_(False))
        .order_by(MediaUpload.created_at.desc(), MediaUpload.id.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    return total, rows


def by_filename(session: Session, filename: str) -> MediaUpload | None:
    return session.query(MediaUpload).filter(MediaUpload.filename == filename).first()


def is_listed(session: Session, filename: str) -> bool:
    """True when an upload row carries this stored filename in the request's reads."""
    return session.scalar(select(MediaUpload.id).where(MediaUpload.filename == filename)) is not None


def notes_embedding(session: Session, url: str) -> list[Entry]:
    """Live, non-private notes whose text contains `url`; the caller's regex decides.

    A private note is encrypted at rest and its content is not readable
    here, which is also why one cannot embed a Library image into one.
    """
    return list(
        session.scalars(
            select(Entry).where(
                Entry.is_deleted.is_(False),
                Entry.is_private.is_(False),
                Entry.content.contains(url),
            )
        ).all()
    )


def attachment_gallery_page(session: Session, limit: int, offset: int) -> tuple[int, list[tuple[Attachment, Entry]]]:
    """(the total, one page of (file, note) newest first) over the files whose note is neither binned nor private.

    The id breaks a tie on `created_at` so two files attached in the same
    second cannot swap places between pages and hide a row.
    """
    visible = (
        select(Attachment, Entry)
        .join(Entry, Attachment.entry_id == Entry.id)
        .where(
            Entry.is_deleted == False,  # noqa: E712
            Entry.is_private == False,  # noqa: E712
        )
    )
    total = session.scalar(select(func.count()).select_from(visible.subquery())) or 0
    rows = session.execute(
        visible.order_by(Attachment.created_at.desc(), Attachment.id.desc()).limit(limit).offset(offset)
    ).all()
    return total, [(a, e) for a, e in rows]


def readings(session: Session, source: str, source_id: int) -> list[tuple]:
    """(kind, page, text, model, ts) of each stored reading of one file, by page then kind."""
    return list(
        session.execute(
            text("SELECT kind, page, text, model, ts FROM readings WHERE source = :s AND source_id = :i ORDER BY page, kind"),
            {"s": source, "i": source_id},
        ).all()
    )


def note_of(session: Session, entry_id: int) -> Entry | None:
    """The note a file belongs to."""
    return session.get(Entry, entry_id)


def attachment_exists(session: Session, attachment_id: int) -> bool:
    return session.get(Attachment, attachment_id) is not None


def restore_attachment(session: Session, row: dict) -> None:
    """Undo of a file delete: its saved row, back as it was."""
    session.add(undo_bin.row_from(Attachment, row))


def create_upload(session: Session, stored_name: str, original_name: str, size: int, board_only: bool) -> MediaUpload:
    """A media row for bytes just stored; the route commits."""
    upload = MediaUpload(filename=stored_name, original_name=original_name, size_bytes=size, board_only=board_only)
    session.add(upload)
    return upload


def of_size(session: Session, size: int) -> list[MediaUpload]:
    """The uploads holding exactly this many bytes, for an import asking whether a file is here already."""
    return list(session.scalars(select(MediaUpload).where(MediaUpload.size_bytes == size)))


def delete_upload(session: Session, upload: MediaUpload) -> None:
    session.delete(upload)


def restore_upload(session: Session, row: dict) -> MediaUpload:
    """Undo of a media delete: its saved row, back (under its old id when that is free), flushed."""
    upload = undo_bin.row_from(MediaUpload, row, keep_id=session.get(MediaUpload, row["id"]) is None)
    session.add(upload)
    session.flush()
    return upload


def by_filenames(session: Session, filenames: Iterable[str]) -> list[MediaUpload]:
    """The Library uploads stored under these names."""
    return list(session.scalars(select(MediaUpload).where(MediaUpload.filename.in_(list(filenames)))))


def sketches_shown(session: Session, contents: Iterable[str]) -> set[str]:
    """The stored names, among the pictures these texts show, that the sketch pad made: one query for a whole page."""
    names = {name for content in contents for name in holds.media_files(content)}
    if not names:
        return set()
    #: Two columns, not rows: a list of thousands of notes asks this on every read.
    found = session.execute(select(MediaUpload.filename, MediaUpload.original_name).where(MediaUpload.filename.in_(names), MediaUpload.original_name.like("sketch-%")))
    return {filename for filename, original in found if holds.is_sketch_name(original)}


def attachment(session: Session, attachment_id: int) -> Attachment | None:
    """One note attachment by id, or None."""
    return session.get(Attachment, attachment_id)


def attachment_names(session: Session, entry_ids: Iterable[int]) -> list[tuple[int, str, str | None]]:
    """(note id, filename, caption) of these notes' attachments, oldest first."""
    return [
        tuple(row)
        for row in session.execute(
            select(Attachment.entry_id, Attachment.filename, Attachment.caption)
            .where(Attachment.entry_id.in_(list(entry_ids)))
            .order_by(Attachment.id)
        )
    ]


def attachments_of(session: Session, entry_id: int, limit: int) -> list[Attachment]:
    """A note's first attachments, oldest first."""
    return list(
        session.scalars(select(Attachment).where(Attachment.entry_id == entry_id).order_by(Attachment.id).limit(limit))
    )
