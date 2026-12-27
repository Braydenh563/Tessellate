"""Saved links as `sync_rows` carries them (L-general-3191). The site's icon and the page's kept text stay where they
were fetched: they are large, and Refresh fetches them again."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import Bookmark, Document, DocumentBookmark, Entry, EntryBookmark
from tessellate.entry.sync_facts import iso, when
from tessellate.entry.sync_rows import Kind
from tessellate.entry.sync_segments import _find
from tessellate.repo import Invalid, bookmarks

#: The words of a link and the longest each may be, as the app's own form has them (`routes_bookmarks`).
_WORDS = {"title": 200, "note": 2000, "group_name": 120, "excerpt": bookmarks.MAX_EXCERPT}
_LONGEST_URL = 2000


def _look(clean: Any, value: object) -> str:
    """An icon or colour the app draws, else its own choice."""
    try:
        return clean(str(value or ""))
    except Invalid:
        return ""


class Bookmarks(Kind):
    name = "bookmark"
    said = "saved link"
    model = Bookmark
    #: One in the bin travels as binned; the log tells of one deleted for good.
    binned = False
    attaches = True

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        """One on a private note or document says what that is about."""
        on = (select(EntryBookmark.bookmark_id).join(Entry, Entry.id == EntryBookmark.entry_id).where(Entry.is_private.is_(True)),
              select(DocumentBookmark.bookmark_id).join(Document, Document.id == DocumentBookmark.document_id)
              .where(Document.is_private.is_(True)))
        return {i: None for found in on for i in session.scalars(found)}

    def record(self, row: Bookmark) -> dict[str, Any]:
        return {"url": row.url, **{k: getattr(row, k) or "" for k in _WORDS}, "tags": bookmarks.tag_list(row.tags),
                "pinned": bool(row.pinned), "is_read": bool(row.is_read), "icon": row.icon or "", "color": row.color or "",
                #: Only when its page said something, for the same reason as the bin below.
                **({"facts": bookmarks.facts_of(row)} if row.facts else {}),
                #: Only when it is in the bin, so a live row reads as it did to a version with no bin for these.
                **({"deleted_at": iso(row.deleted_at)} if row.deleted_at else {})}

    def values(self, line: dict) -> dict[str, Any]:
        try:
            url = bookmarks.normalise_url(str(line.get("url") or ""))
        except Invalid as why:
            raise ValueError(str(why.detail)) from why
        if len(url) > _LONGEST_URL:
            raise ValueError("an address this long is never saved")
        tags = line.get("tags")
        return {"url": url, **{k: str(line.get(k) or "")[:longest] for k, longest in _WORDS.items()},
                "tags": bookmarks.clean_tags(tags if isinstance(tags, list) else []),
                "pinned": line.get("pinned") is True, "is_read": line.get("is_read") is True,
                "icon": _look(bookmarks.clean_icon, line.get("icon")), "color": _look(bookmarks.clean_color, line.get("color")),
                "facts": bookmarks.clean_facts(line.get("facts")),
                "deleted_at": clock.naive_utc(when(line.get("deleted_at")))}

    def changing(self, row: Bookmark, values: dict[str, Any]) -> dict[str, Any]:
        """What was fetched belongs to the old address, as `bookmarks.update` has it."""
        return {"favicon": "", "page_text": "", "picture": ""} if values["url"] != row.url else {}

    def remove(self, session: Session, names: Any, row: Bookmark, private: bool) -> bool:
        """For good: one made private on the other computer keeps no readable copy here, the bin included."""
        if row.deleted_at is None:
            bookmarks.delete(session, row.id)
        bookmarks.purge(session, row)
        return True

    def end(self, session: Session, names: Any, row: Bookmark) -> bool:
        """To the bin here; one already there goes for good, as it did on the other computer."""
        if row.deleted_at is None:
            bookmarks.delete(session, row.id)
        else:
            bookmarks.purge(session, row)
        return True

    def attached(self, session: Session, names: Any) -> dict[int, list[str]]:
        out: dict[int, list[str]] = {}
        for i, entry_id in session.execute(select(EntryBookmark.bookmark_id, EntryBookmark.entry_id).order_by(EntryBookmark.id)):
            if sid := names.note(entry_id):
                out.setdefault(i, []).append(f"note|{sid}")
        for i, doc_id in session.execute(select(DocumentBookmark.bookmark_id, DocumentBookmark.document_id)):
            out.setdefault(i, []).append(f"document|{names.of('document', doc_id)}")
        return out

    def attach(self, session: Session, names: Any, row_id: int, on: str, put: bool) -> bool:
        kind, _, sid = on.partition("|")
        if kind == "note":
            owner = _find(session, names.device, sid)
        else:
            local = names.local("document", sid)
            owner = session.get(Document, local) if local is not None else None
        if owner is None or owner.is_private:
            return False
        change = {("note", True): bookmarks.attach_to_entry, ("note", False): bookmarks.detach_from_entry,
                  ("document", True): bookmarks.attach_to_document, ("document", False): bookmarks.detach_from_document}
        change["note" if kind == "note" else "document", put](session, owner.id, row_id)
        return True

    def words(self, row: Bookmark) -> str:
        return (row.title or row.url)[:200]
