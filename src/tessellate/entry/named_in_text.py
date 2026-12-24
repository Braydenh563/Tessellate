"""The documents and files a note's text names, for its connections (L-general-4811)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Attachment, Entry, MediaUpload, like_escape
from tessellate.entry import manager_text, manager_wiki
from tessellate.repo import documents as documents_repo


def add(session: Session, entry: Entry, documents: list[dict], files: list[dict]) -> None:
    """Add the documents and files this note's `[[links]]` and `![[embeds]]` name."""
    #: A note showing a document in place said "Nothing is joined to this note yet" (L-general-4811).
    known = {doc["id"] for doc in documents}
    urls = {item["url"] for item in files}
    for name in manager_wiki.wiki_link_targets(manager_text.readable_content(entry)):
        name = name.partition("#")[0].strip().lower()
        if not name:
            continue
        docs = documents_repo.titled(session, name)
        if docs:
            if docs[0].id not in known:
                known.add(docs[0].id)
                documents.append({"id": docs[0].id, "title": docs[0].title, "file_type": docs[0].file_type})
            continue
        for item in _files_called(session, name):
            if item["url"] not in urls:
                urls.add(item["url"])
                files.append(item)


def _files_called(session: Session, name: str) -> list[dict]:
    """The first upload or attachment called `name`, extension or not, as the editor's embed finds it."""
    pattern = like_escape(name) + "%"
    uploads = select(MediaUpload).where(MediaUpload.original_name.ilike(pattern, escape=LIKE_ESCAPE)).order_by(MediaUpload.id)
    attached = (
        select(Attachment).join(Entry, Entry.id == Attachment.entry_id)
        .where(Entry.is_deleted.is_(False), Entry.is_private.is_(False),
               Attachment.filename.ilike(pattern, escape=LIKE_ESCAPE))
        .order_by(Attachment.id)
    )
    rows = [(row.original_name, row.filename, f"/media/{row.filename}", row.caption or "") for row in session.scalars(uploads)]
    rows += [(row.filename, row.filename, f"/files/{row.id}", "") for row in session.scalars(attached)]
    for shown, stored, url, caption in rows:
        lower = (shown or "").lower()
        if name in (lower, lower.rsplit(".", 1)[0]):
            return [{"name": stored, "original_name": shown, "url": url, "caption": caption}]
    return []
