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

from tessellate.core import clock, filetypes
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
    #: Every space's name, when this request already read them (`search.extras`, one statement fewer per search).
    known = session.info.get(SPACE_NAMES)
    if known is not None and spaces <= known.keys():
        return {space_id: known[space_id] for space_id in spaces}
    return {space_id: name for space_id, name in session.execute(select(Space.id, Space.name).where(Space.id.in_(spaces)))}


#: `session.info` key for {space id: name}, set by whoever read every space in this request.
SPACE_NAMES = "tessellate.space_names"


def _in(space: str, names: dict[str, str]) -> str:
    return f"In {names.get(space) or ('your default space' if space in ('', 'default') else space)}"


def _note_titles(session: Session, ids: set[int]) -> dict[int, str]:
    from tessellate.core.database import Entry
    from tessellate.search import title_rank

    if not ids:
        return {}
    return {i: title_rank.opening(content, 60) for i, content in session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(ids)))}


def _rows(session: Session, model, source_ids: set[int]) -> dict:  # noqa: ANN001
    """`{id: row}` of one model for the ids a page holds; no query when it holds none."""
    if not source_ids:
        return {}
    return {row.id: row for row in session.scalars(select(model).where(model.id.in_(source_ids)))}


class _Page:
    """The rows a page of hits points at, each fetched once: a page is one query per table."""

    def __init__(self, session: Session, hits: list[dict]) -> None:
        from tessellate.core.database import Attachment, BoardLibraryItem, Document, Goal, MediaUpload, Recording, Reminder

        by_source: dict[str, set[int]] = {}
        for hit in hits:
            by_source.setdefault(hit["source"], set()).add(hit["id"])
        pick = lambda *names: set().union(*(by_source.get(name, set()) for name in names))  # noqa: E731
        self.attachments = _rows(session, Attachment, pick("attachments", "attachment_images"))
        self.uploads = _rows(session, MediaUpload, pick("media", "media_images"))
        self.docs = _rows(session, Document, pick("code_files"))
        self.recordings = _rows(session, Recording, pick("recordings"))
        self.snippets = _rows(session, BoardLibraryItem, pick("snippets"))
        self.reminders = _rows(session, Reminder, pick("reminders"))
        self.goals = _rows(session, Goal, pick("goals"))
        owners = {a.entry_id for a in self.attachments.values() if a.entry_id} | {r.entry_id for r in self.recordings.values() if r.entry_id}
        self.titles = _note_titles(session, owners)
        self.names = _space_names(session, {hit.get("space") or "default" for hit in hits})

    def on_note(self, entry_id: int | None) -> str:
        return f"On the note \u201c{self.titles.get(entry_id) or 'Untitled'}\u201d"


def _attachment_facts(page: _Page, hit: dict) -> dict:
    att = page.attachments.get(hit["id"])
    if att is None:
        return {}
    facts = {"type": type_word(att.filename, att.mime), "where": page.on_note(att.entry_id)}
    if hit["source"] == "attachment_images":
        facts["thumb"] = f"/files/{att.id}"
    return facts


def _upload_facts(page: _Page, hit: dict) -> dict:
    media = page.uploads.get(hit["id"])
    if media is None:
        return {}
    facts = {"type": type_word(media.original_name or media.filename), "where": _in(hit.get("space") or "default", page.names).replace("In ", "In the Library, ", 1)}
    if hit["source"] == "media_images":
        facts["thumb"] = f"/media/{media.filename}"
    return facts


def _code_facts(page: _Page, hit: dict) -> dict:
    doc = page.docs.get(hit["id"])
    return {"type": filetypes.get(doc.file_type if doc else None).label}


def _snippet_facts(page: _Page, hit: dict) -> dict:
    item = page.snippets.get(hit["id"])
    language = (item.payload or {}).get("language") if item else None
    return {"type": filetypes.get(language).label + " snippet", "where": "In your code snippets"}


def _dated(due: str, done: bool) -> dict:
    """A dated row says when it is due, read from the record here: the index's copy of the day can be old."""
    return {"due": due, "written": due[:10], "done": done}


def _reminder_facts(page: _Page, hit: dict) -> dict:
    rem = page.reminders.get(hit["id"])
    facts = {"where": "In Reminders"}
    if rem is not None and rem.due_at is not None:
        facts |= _dated(clock.aware_utc(rem.due_at).isoformat(), bool(rem.done))
    return facts


def _goal_facts(page: _Page, hit: dict) -> dict:
    goal = page.goals.get(hit["id"])
    facts = {"where": "In Goals"}
    if goal is not None and goal.target_date:
        facts |= _dated(goal.target_date, goal.done_at is not None)
    return facts


def _recording_facts(page: _Page, hit: dict) -> dict:
    rec = page.recordings.get(hit["id"])
    return {"where": page.on_note(rec.entry_id)} if rec is not None and rec.entry_id else {}


#: What a hit's source adds: a function of the page's rows, or a fixed line.
_FACTS = {
    "attachments": _attachment_facts,
    "attachment_images": _attachment_facts,
    "media": _upload_facts,
    "media_images": _upload_facts,
    "code_files": _code_facts,
    "snippets": _snippet_facts,
    "recordings": _recording_facts,
    "diagrams": lambda page, hit: {"type": "Diagram"},
    "goals": _goal_facts,
    "reminders": _reminder_facts,
}


def decorate(session: Session, hits: list[dict]) -> list[dict]:
    """`hits` (as_dict rows) with `where`, `type`, `thumb`, and a snippet when theirs was only the title."""
    page = _Page(session, hits)
    out: list[dict] = []
    for hit in hits:
        facts = {"where": _in(hit.get("space") or "default", page.names)}
        facts.update(_FACTS.get(hit["source"], lambda page, hit: {})(page, hit))
        out.append({**hit, **{key: value for key, value in facts.items() if value}})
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
