"""Library items for the kinds the box could not reach: pictures, recordings, links, and what a search finds.

L-general-178: the Library listed attached files and no picture, and `?q=` was ignored for files, tags
and everything here. One engine answers (`search.engine`, no second search): a query asks it for the
kinds the Library's own LIKE cannot read (the words on a board, a picture's caption or OCR text, a
transcript, a link's note) and each hit becomes a card of its own kind.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.search import engine
from tessellate.search import index_kinds
from tessellate.search.hit_facts import type_word

PER_KIND_LIMIT = 200
_ASKED = ["board", "map", "file", "image", "recording", "bookmark"]


def hits_by_source(session: Session, q: str) -> dict[str, dict[int, object]]:
    """`{source: {ref_id: hit}}` for the kinds the Library's text match cannot read. Empty without a query."""
    if not q:
        return {}
    found: dict[str, dict[int, object]] = {}
    for hit in engine.search(session, q, limit=PER_KIND_LIMIT, hybrid=False, kinds=_ASKED):
        found.setdefault(hit.source, {})[hit.ref_id] = hit
    return found


def _reason(hit) -> str:  # noqa: ANN001
    return (hit.snippet if hit is not None else "") or ""


def _text(*parts: str | None) -> str:
    return " ".join(" ".join(str(p).split()) for p in parts if p).strip()


def pictures(session: Session, q: str, found: dict[str, dict[int, object]]) -> list[dict]:
    """Every picture: one attached to a note and one uploaded to the Library, newest first.
    With a query, the ones the engine found by title, caption or OCR text."""
    from tessellate.core.database import Attachment, Entry, MediaUpload

    items: list[dict] = []
    stmt = (
        select(Attachment)
        .join(Entry, Attachment.entry_id == Entry.id)
        .where(Entry.is_deleted == False, Entry.is_private == False, Attachment.mime.like("image/%"))  # noqa: E712
        .order_by(Attachment.created_at.desc())
    )
    if q:
        stmt = stmt.where(Attachment.id.in_(list(found.get("attachment_images", {})) or [0]))
    for att in session.scalars(stmt.limit(PER_KIND_LIMIT)):
        hit = found.get("attachment_images", {}).get(att.id)
        items.append(_picture(att.id, "attachment", att.filename, _text(att.caption, att.ocr_text), att.created_at, att.size, att.mime, att.entry_id, hit, thumb_attachment_id=att.id))
    stmt = select(MediaUpload).where(MediaUpload.board_only == False).order_by(MediaUpload.created_at.desc())  # noqa: E712
    ids = found.get("media_images", {})
    if q:
        stmt = stmt.where(MediaUpload.id.in_(list(ids) or [0]))
    for media in session.scalars(stmt.limit(PER_KIND_LIMIT)):
        if not index_kinds._media_is_image(media.filename):
            continue
        items.append(_picture(media.id, "media", media.original_name or media.filename, _text(media.caption, media.ocr_text), media.created_at, 0, "image/" + media.filename.rsplit(".", 1)[-1].lower(), None, ids.get(media.id), thumb_url=f"/media/{media.filename}"))
    return items


def _picture(ref, source, title, own_text, when, size, mime, entry_id, hit, **thumb) -> dict:  # noqa: ANN001
    return {
        "kind": "image",
        "source": source,
        "id": ref,
        "title": title or "Picture",
        #: Its own words (caption, then OCR text), or the line the search matched: never the note around it.
        "preview": (_reason(hit) or own_text)[:240],
        "updated_at": when.isoformat(),
        "detail": "Image" + (f" · {size // 1024} KB" if size else ""),
        "size": size or 0,
        "entry_id": entry_id,
        "mime": mime,
        "pinned": False,
        **thumb,
    }


def recordings(session: Session, found: dict[str, dict[int, object]]) -> list[dict]:
    """Recordings the search found by title or transcript."""
    from tessellate.core.database import Recording

    ids = found.get("recordings", {})
    if not ids:
        return []
    out = []
    for rec in session.scalars(select(Recording).where(Recording.id.in_(list(ids)))):
        seconds = (rec.duration_ms or 0) // 1000
        out.append(
            {
                "kind": "recording",
                "id": rec.id,
                "title": rec.title or "Recording",
                "preview": _reason(ids[rec.id])[:240],
                "updated_at": rec.created_at.isoformat() if getattr(rec, "created_at", None) else "",
                "detail": f"Audio · {seconds // 60}:{seconds % 60:02d}",
                "size": rec.size_bytes or 0,
                "entry_id": rec.entry_id,
                "mime": rec.mime,
                "pinned": False,
            }
        )
    return out


def links(session: Session, found: dict[str, dict[int, object]]) -> list[dict]:
    """Saved links the search found by title, address or note."""
    from tessellate.core.database import Bookmark

    ids = found.get("bookmarks", {})
    if not ids:
        return []
    marks = session.scalars(select(Bookmark).where(Bookmark.id.in_(list(ids))))
    return [
        {
            "kind": "link",
            "id": mark.id,
            "title": mark.title or mark.url,
            "preview": (_reason(ids[mark.id]) or mark.note or "")[:240],
            "updated_at": mark.created_at.isoformat() if getattr(mark, "created_at", None) else "",
            "detail": mark.url,
            "size": 0,
            "entry_id": None,
            "mime": None,
            "pinned": bool(mark.pinned),
            "url": mark.url,
        }
        for mark in marks
    ]


def extra_entries(session: Session, found: dict[str, dict[int, object]], have: set[int]) -> list:
    """Boards and maps the engine found by the words on them, which the notes' text match missed."""
    from tessellate.core.database import Entry

    ids = (set(found.get("boards", {})) | set(found.get("maps", {}))) - have
    if not ids:
        return []
    return list(session.scalars(select(Entry).where(Entry.id.in_(ids), Entry.is_deleted == False, Entry.is_private == False, Entry.is_board == True)))  # noqa: E712


def file_facts(att, hit) -> tuple[str, str]:  # noqa: ANN001
    """A file's own type word line and its own text (the search's reason, else its OCR text), not its note's."""
    own = _reason(hit) or _text(getattr(att, "caption", None), getattr(att, "ocr_text", None))
    return type_word(att.filename, att.mime), own[:240]


__all__ = ["extra_entries", "file_facts", "hits_by_source", "links", "pictures", "recordings", "json"]
