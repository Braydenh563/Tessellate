"""Library items for the kinds the box could not reach: pictures, recordings, links, and what a search finds.

L-general-178: the Library listed attached files and no picture, and `?q=` was ignored for files, tags
and everything here. One engine answers (`search.engine`, no second search): a query asks it for the
kinds the Library's own LIKE cannot read (the words on a board, a picture's caption or OCR text, a
transcript, a link's note) and each hit becomes a card of its own kind.
"""
from __future__ import annotations

import json
import mimetypes
import re

from sqlalchemy.orm import Session

from tessellate.core.picture_kinds import PICTURES
from tessellate.repo import bookmarks as bookmarks_repo
from tessellate.repo import contacts as contacts_repo
from tessellate.repo import library as library_repo
from tessellate.search import engine
from tessellate.search.hit_facts import type_word

#: Per kind, not overall. A notebook with 300 documents and 4 chats should not
#: hand back 300 documents and no chats, every kind gets its own allowance, so
#: the filter chips are never empty for a reason nobody can see.
PER_KIND_LIMIT = 200
_ASKED = ["board", "map", "file", "image", "recording", "bookmark"]


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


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


def pictures(session: Session, q: str, found: dict[str, dict[int, object]], rows: list) -> list[dict]:
    """Every picture: one attached to a note and one uploaded to the Library, newest first.
    With a query, the ones the engine found by title, caption or OCR text. `rows` is the Files read
    (`repo.library.attached_files`), so the attachments cost no query of their own."""
    items: list[dict] = []
    hits = found.get("attachment_images", {})
    pictures = [att for att, _entry in rows if (att.mime or "").startswith("image/") and (not q or att.id in hits)]
    for att in pictures[:PER_KIND_LIMIT]:
        hit = hits.get(att.id)
        items.append(_picture(att.id, "attachment", att.filename, _text(att.caption, att.ocr_text), att.created_at, att.size, att.mime, att.entry_id, hit, thumb_attachment_id=att.id))
    ids = found.get("media_images", {})
    items.extend(
        _picture(media.id, "media", media.original_name or media.filename, _text(media.caption, media.ocr_text), media.created_at, 0, "image/" + media.filename.rsplit(".", 1)[-1].lower(), None, ids.get(media.id), thumb_url=f"/media/{media.filename}")
        for media in library_repo.found_media(session, list(ids) if q else None, PER_KIND_LIMIT, PICTURES, having=True)
    )
    return items


def uploads(session: Session, q: str, found: dict[str, dict[int, object]]) -> list[dict]:
    """Every file uploaded to the Library that is no picture (L-general-3341): no note holds it, so it carries its own
    address, and `source` says which table its id is in."""
    hits = found.get("media", {})
    return [
        {
            "kind": "file",
            "source": "media",
            "id": media.id,
            "title": media.original_name or media.filename,
            "preview": (_reason(hits.get(media.id)) or _text(media.caption, media.ocr_text))[:240],
            "updated_at": media.created_at.isoformat(),
            "detail": f"{human_size(media.size_bytes or 0)} · {type_word(media.filename)}",
            "size": media.size_bytes or 0,
            "entry_id": None,
            "mime": mimetypes.guess_type(media.filename)[0],
            "pinned": False,
            "url": f"/media/{media.filename}",
        }
        for media in library_repo.found_media(session, list(hits) if q else None, PER_KIND_LIMIT, PICTURES, having=False)
    ]


def _picture(ref, source, title, own_text, when, size, mime, entry_id, hit, **thumb) -> dict:  # noqa: ANN001
    return {
        "kind": "image",
        "source": source,
        "id": ref,
        "title": title or "Picture",
        #: Its own words (caption, then OCR text), or the line the search matched: never the note around it.
        "preview": (_reason(hit) or own_text)[:240],
        "updated_at": when.isoformat(),
        "detail": "Image" + (f" · {human_size(size)}" if size else ""),
        "size": size or 0,
        "entry_id": entry_id,
        "mime": mime,
        "pinned": False,
        **thumb,
    }


def recordings(session: Session, q: str, found: dict[str, dict[int, object]]) -> list[dict]:
    """Every recording, or with a query the ones the search found by title or transcript (L-general-4611)."""
    ids = found.get("recordings", {})
    if q and not ids:
        return []
    out = []
    for rec in library_repo.recordings_by_ids(session, list(ids) if q else None, PER_KIND_LIMIT):
        seconds = (rec.duration_ms or 0) // 1000
        out.append(
            {
                "kind": "recording",
                "id": rec.id,
                "title": rec.title or "Recording",
                "preview": _reason(ids.get(rec.id))[:240],
                "updated_at": rec.created_at.isoformat() if getattr(rec, "created_at", None) else "",
                "detail": f"Audio · {seconds // 60}:{seconds % 60:02d}",
                "size": rec.size_bytes or 0,
                "entry_id": rec.entry_id,
                "mime": rec.mime,
                "pinned": False,
            }
        )
    return out


def _address(url: str) -> tuple[str, str]:
    """A link's site, and its address without "https://www.": how the Bookmarks list says them (`bookmarkAddress`)."""
    bare = re.sub(r"^[a-z][a-z0-9+.-]*://(?:www\.)?", "", url.strip(), flags=re.IGNORECASE).rstrip("/")
    return re.split(r"[/?#]", bare)[0] or url, bare or url


def links(session: Session, q: str, found: dict[str, dict[int, object]]) -> list[dict]:
    """Every saved link, or with a query the ones the search found by title, address or note."""
    ids = found.get("bookmarks", {})
    if q and not ids:
        return []
    marks = bookmarks_repo.by_ids(session, list(ids)) if q else bookmarks_repo.first(session, PER_KIND_LIMIT)
    return [
        {
            "kind": "link",
            "id": mark.id,
            "title": mark.title or _address(mark.url)[1],
            "preview": (_reason(ids.get(mark.id)) or mark.note or "")[:240],
            "updated_at": mark.created_at.isoformat() if getattr(mark, "created_at", None) else "",
            "detail": _address(mark.url)[0],
            "size": 0,
            "entry_id": None,
            "mime": None,
            "pinned": bool(mark.pinned),
            "url": mark.url,
        }
        for mark in marks
    ]


def contacts(session: Session, q: str) -> list[dict]:
    """The people a query names, by the Contacts tab's own search. Only with a query: that tab lists them whole."""
    if not q:
        return []
    return [
        {
            "kind": "contact",
            "id": person["id"],
            "title": person["name"],
            "preview": person["description"] or "",
            "updated_at": person["updated_at"] or "",
            "detail": ", ".join(person["also_called"]),
            "size": 0,
            "entry_id": None,
            "mime": None,
            "pinned": False,
            "private": person["is_private"],
        }
        for person in contacts_repo.listing(session, q)[:PER_KIND_LIMIT]
        if not person["locked"]
    ]


def extra_entries(session: Session, found: dict[str, dict[int, object]], have: set[int]) -> list:
    """Boards and maps the engine found by the words on them, which the notes' text match missed."""
    ids = (set(found.get("boards", {})) | set(found.get("maps", {}))) - have
    if not ids:
        return []
    return library_repo.boards_by_ids(session, ids)


def file_facts(att, hit) -> tuple[str, str]:  # noqa: ANN001
    """A file's own type word line and its own text (the search's reason, else its OCR text), not its note's."""
    own = _reason(hit) or _text(getattr(att, "caption", None), getattr(att, "ocr_text", None))
    return type_word(att.filename, att.mime), own[:240]


__all__ = ["contacts", "extra_entries", "file_facts", "human_size", "hits_by_source", "links", "pictures", "recordings", "uploads", "json"]
