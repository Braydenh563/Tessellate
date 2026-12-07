"""What a search row says besides its title: where the thing lives, what kind of file it is, a thumbnail.

L-general-178 and 179: a hit was a title, a glyph, a kind chip and a date. A person looking for a
picture of a receipt could not tell the photo from the note around it, and "Spreadsheet" or "PDF"
was a MIME string in a detail line nowhere near the search. These facts are added to the page's
hits only (one query per kind per page), never to the ranking: the engine decides which rows
answer, this module says what each one is.

`decorate(session, hits)` returns each hit's JSON dict with four more keys: `where` (a line: the
space, and the note or board a file hangs on), `type` (a word for what it is: Image, PDF,
Spreadsheet, a code file's language), `thumb` (a URL the row may draw, images only) and `snippet`
(the reading that matched, when the engine's own snippet was only the title again).
"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import filetypes
from tessellate.search.snippet import clip_words

#: A word per file extension, for a file whose MIME is the long form
#: ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet").
_TYPE_WORDS = {
    "pdf": "PDF",
    "xlsx": "Spreadsheet", "xls": "Spreadsheet", "ods": "Spreadsheet", "csv": "Spreadsheet", "tsv": "Spreadsheet",
    "docx": "Word document", "doc": "Word document", "odt": "Word document", "rtf": "Word document", "pages": "Word document",
    "pptx": "Presentation", "ppt": "Presentation", "odp": "Presentation", "key": "Presentation",
    "txt": "Text file", "md": "Text file", "log": "Text file",
    "zip": "Archive", "gz": "Archive", "tar": "Archive", "7z": "Archive", "rar": "Archive",
    "epub": "Book", "mobi": "Book",
    "json": "Data file", "xml": "Data file", "yaml": "Data file",
}
_AUDIO = frozenset({"mp3", "wav", "m4a", "ogg", "flac", "aac", "opus", "webm"})
_VIDEO = frozenset({"mp4", "mov", "mkv", "avi", "webm"})


def type_word(filename: str | None, mime: str | None = "") -> str:
    """"Spreadsheet", "PDF", "Image", "Audio" and so on, from the extension first (the MIME of an
    office file is a paragraph) and the MIME's family second; "File" when nothing says."""
    ext = Path(filename or "").suffix.lower().lstrip(".")
    mime = (mime or "").lower()
    if mime.startswith("image/"):
        return "Image"
    if ext in _TYPE_WORDS:
        return _TYPE_WORDS[ext]
    if mime.startswith("audio/") or ext in _AUDIO:
        return "Audio"
    if mime.startswith("video/") or ext in _VIDEO:
        return "Video"
    if mime == "application/pdf":
        return "PDF"
    if mime.startswith("text/"):
        return "Text file"
    return ext.upper() if 1 <= len(ext) <= 5 else "File"


def _space_names(session: Session, spaces: set[str]) -> dict[str, str]:
    from tessellate.core.database import Space

    if not spaces:
        return {}
    return {space_id: name for space_id, name in session.execute(select(Space.id, Space.name).where(Space.id.in_(spaces)))}


def _in(space: str, names: dict[str, str]) -> str:
    return f"In {names.get(space) or ('your default space' if space in ('', 'default') else space)}"


def _note_titles(session: Session, ids: set[int]) -> dict[int, str]:
    from tessellate.core.database import Entry
    from tessellate.search import title_rank

    if not ids:
        return {}
    return {i: title_rank.opening(content, 60) for i, content in session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(ids)))}


def decorate(session: Session, hits: list[dict]) -> list[dict]:
    """`hits` (as_dict rows) with `where`, `type`, `thumb`, and a snippet when theirs was only the title."""
    from tessellate.core.database import Attachment, BoardLibraryItem, Document, MediaUpload, Recording

    by_source: dict[str, set[int]] = {}
    for hit in hits:
        by_source.setdefault(hit["source"], set()).add(hit["id"])
    attachments = {a.id: a for a in session.scalars(select(Attachment).where(Attachment.id.in_(by_source.get("attachments", set()) | by_source.get("attachment_images", set()))))} if by_source.get("attachments") or by_source.get("attachment_images") else {}
    uploads = {m.id: m for m in session.scalars(select(MediaUpload).where(MediaUpload.id.in_(by_source.get("media", set()) | by_source.get("media_images", set()))))} if by_source.get("media") or by_source.get("media_images") else {}
    docs = {d.id: d.file_type for d in session.scalars(select(Document).where(Document.id.in_(by_source.get("code_files", set()))))} if by_source.get("code_files") else {}
    recordings = {r.id: r.entry_id for r in session.scalars(select(Recording).where(Recording.id.in_(by_source.get("recordings", set()))))} if by_source.get("recordings") else {}
    snippets = {s.id: s.payload for s in session.scalars(select(BoardLibraryItem).where(BoardLibraryItem.id.in_(by_source.get("snippets", set()))))} if by_source.get("snippets") else {}
    owners = {a.entry_id for a in attachments.values() if a.entry_id} | {e for e in recordings.values() if e}
    titles = _note_titles(session, owners)
    names = _space_names(session, {hit.get("space") or "default" for hit in hits})

    out: list[dict] = []
    for hit in hits:
        facts = {"where": _in(hit.get("space") or "default", names), "type": "", "thumb": ""}
        source, ref = hit["source"], hit["id"]
        if source in ("attachments", "attachment_images") and ref in attachments:
            att = attachments[ref]
            facts["type"] = type_word(att.filename, att.mime)
            facts["where"] = f"On the note “{titles.get(att.entry_id) or 'Untitled'}”"
            if source == "attachment_images":
                facts["thumb"] = f"/files/{att.id}"
        elif source in ("media", "media_images") and ref in uploads:
            media = uploads[ref]
            facts["type"] = type_word(media.original_name or media.filename)
            facts["where"] = _in(hit.get("space") or "default", names).replace("In ", "In the Library, ", 1)
            if source == "media_images":
                facts["thumb"] = f"/media/{media.filename}"
        elif source == "code_files":
            facts["type"] = filetypes.get(docs.get(ref)).label
        elif source == "snippets":
            facts["type"] = filetypes.get((snippets.get(ref) or {}).get("language")).label + " snippet"
            facts["where"] = "In your code snippets"
        elif source == "diagrams":
            facts["type"] = "Diagram"
        elif source == "recordings" and recordings.get(ref):
            facts["where"] = f"On the note “{titles.get(recordings[ref]) or 'Untitled'}”"
        elif source == "goals":
            facts["where"] = "In Goals"
        elif source == "reminders":
            facts["where"] = "In Reminders"
        out.append({**hit, **{k: v for k, v in facts.items() if v}})
    return out


def own_snippet(hit: dict, body: str) -> str:
    """The first line of `body` that is not the title again, for a row whose snippet was only its title."""
    title = (hit.get("title") or "").strip().lstrip("# ").strip()
    for line in str(body or "").splitlines():
        flat = line.strip().lstrip("# ").strip()
        if flat and flat != title:
            return clip_words(flat, 160)
    return ""


__all__ = ["decorate", "own_snippet", "type_word"]
