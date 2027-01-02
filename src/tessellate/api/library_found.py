"""Library items for the kinds the box could not reach: pictures, recordings, links, and what a search finds.

L-general-178: the Library listed attached files and no picture, and `?q=` was ignored for files, tags
and everything here. `words` (`found_words`) is what the one search found: each builder lists the found
rows of its kind, with the line that holds the words.
"""
from __future__ import annotations

import json
import mimetypes
import re

from sqlalchemy.orm import Session

from tessellate.api.found_words import FoundWords
from tessellate.core.database import Attachment, MediaUpload, Recording
from tessellate.core.picture_kinds import PICTURES
from tessellate.repo import bookmarks as bookmarks_repo
from tessellate.repo import contacts as contacts_repo
from tessellate.repo import library as library_repo
from tessellate.search.hit_facts import type_word

#: Per kind, not overall. A notebook with 300 documents and 4 chats should not
#: hand back 300 documents and no chats, every kind gets its own allowance, so
#: the filter chips are never empty for a reason nobody can see.
PER_KIND_LIMIT = 200


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _text(*parts: str | None) -> str:
    return " ".join(" ".join(str(p).split()) for p in parts if p).strip()


def pictures(session: Session, words: FoundWords, rows: list) -> list[dict]:
    """Every picture: one attached to a note and one uploaded to the Library, newest first.
    With a query, the ones found by title, caption or OCR text. `rows` is the Files read
    (`repo.library.attached_files`), so the attachments cost no query of their own."""
    held = [att for att, _entry in rows if (att.mime or "").startswith("image/")][:PER_KIND_LIMIT]
    said = words.reasons(Attachment, [att.id for att in held])
    items = [
        _picture(att.id, "attachment", att.filename, said.get(att.id) or _text(att.caption, att.ocr_text), att.created_at, att.size, att.mime, att.entry_id, thumb_attachment_id=att.id)
        for att in held
    ]
    media = library_repo.found_media(session, PER_KIND_LIMIT, PICTURES, having=True, among=words.among)
    said = words.reasons(MediaUpload, [one.id for one in media])
    items.extend(
        _picture(one.id, "media", one.original_name or one.filename, said.get(one.id) or _text(one.caption, one.ocr_text), one.created_at, 0, "image/" + one.filename.rsplit(".", 1)[-1].lower(), None, thumb_url=f"/media/{one.filename}")
        for one in media
    )
    return items


def uploads(session: Session, words: FoundWords) -> list[dict]:
    """Every file uploaded to the Library that is no picture (L-general-3341): no note holds it, so it carries its own
    address, and `source` says which table its id is in."""
    found = library_repo.found_media(session, PER_KIND_LIMIT, PICTURES, having=False, among=words.among)
    said = words.reasons(MediaUpload, [media.id for media in found])
    return [
        {
            "kind": "file",
            "source": "media",
            "id": media.id,
            "title": media.original_name or media.filename,
            "preview": (said.get(media.id) or _text(media.caption, media.ocr_text))[:240],
            "updated_at": media.created_at.isoformat(),
            "detail": f"{human_size(media.size_bytes or 0)} · {type_word(media.filename)}",
            "size": media.size_bytes or 0,
            "entry_id": None,
            "mime": mimetypes.guess_type(media.filename)[0],
            "pinned": False,
            "url": f"/media/{media.filename}",
        }
        for media in found
    ]


def _picture(ref, source, title, own_text, when, size, mime, entry_id, **thumb) -> dict:  # noqa: ANN001
    return {
        "kind": "image",
        "source": source,
        "id": ref,
        "title": title or "Picture",
        #: Its own words (caption, then OCR text), or the line the search matched: never the note around it.
        "preview": own_text[:240],
        "updated_at": when.isoformat(),
        "detail": "Image" + (f" · {human_size(size)}" if size else ""),
        "size": size or 0,
        "entry_id": entry_id,
        "mime": mime,
        "pinned": False,
        **thumb,
    }


def recordings(session: Session, words: FoundWords) -> list[dict]:
    """Every recording, or with a query the ones the search found by title or transcript (L-general-4611)."""
    found = library_repo.recordings(session, PER_KIND_LIMIT, words.among)
    said = words.reasons(Recording, [rec.id for rec in found])
    out = []
    for rec in found:
        seconds = (rec.duration_ms or 0) // 1000
        out.append(
            {
                "kind": "recording",
                "id": rec.id,
                "title": rec.title or "Recording",
                "preview": said.get(rec.id, "")[:240],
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


def links(session: Session, words: FoundWords) -> list[dict]:
    """Every saved link, or with a query the ones the search found by title, address or note."""
    marks = bookmarks_repo.first(session, PER_KIND_LIMIT, among=words.among)
    said = words.reasons(bookmarks_repo.Bookmark, [mark.id for mark in marks])
    return [
        {
            "kind": "link",
            "id": mark.id,
            "title": mark.title or _address(mark.url)[1],
            "preview": (said.get(mark.id) or mark.note or "")[:240],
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


def contacts(session: Session, words: FoundWords) -> list[dict]:
    """The people a query names, by the Contacts tab's own search. Only with a query: that tab lists them whole."""
    if not words.terms or words.of_one_kind:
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
        for person in contacts_repo.listing(session, " ".join(words.terms))[:PER_KIND_LIMIT]
        if not person["locked"]
    ]


def file_facts(att, said: str) -> tuple[str, str]:  # noqa: ANN001
    """A file's own type word line and its own text (the line the search found, else its OCR text), not its note's."""
    own = said or _text(getattr(att, "caption", None), getattr(att, "ocr_text", None))
    return type_word(att.filename, att.mime), own[:240]


__all__ = ["contacts", "file_facts", "human_size", "links", "pictures", "recordings", "uploads", "json"]
