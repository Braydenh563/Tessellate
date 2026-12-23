"""The Library's own files (pictures, PDFs, sounds) as `sync_rows` carries them (L-general-4797): the row here, and its
bytes after every row is in (`sync_bytes`). The words read out of a picture stay behind: each computer reads its own.

One a private note or board shows stays home, as its note's words do. One made private after it went out is taken back
from the other computer, unless something there still shows it."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime
from pathlib import PurePath
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import clock, events, file_drop, media_gc, reading_bin, recordings, sync_state, transcript, vault
from tessellate.core.database import Category, Entry, MediaUpload, Recording
from tessellate.entry import manager, private_files
from tessellate.entry.folder_files import STORED_NAME
from tessellate.entry.sync_facts import iso, when
from tessellate.entry.sync_rows import Kind
from tessellate.entry.sync_segments import _find, note_sid
from tessellate.entry.tagnames import normalise_tags
from tessellate.repo import library_meta

#: A stored file's name: this app makes every one of them, so nothing else is let in.
_SUFFIX = re.compile(r"(\.[a-z0-9_-]{1,11})?")
_LONGEST_CAPTION = 4000


def filed(session: Session, row: Any) -> dict[str, Any]:
    """What a person filed it under, as `core/filed.py` keeps it."""
    category = session.get(Category, row.category_id) if row.category_id is not None else None
    return {"tags": manager.tags_from_json(row.tags), "properties": library_meta.properties_of(row), "category": category.name if category else ""}


def filing(line: dict) -> dict[str, str]:
    """The tags and properties of a line, checked as the Library's own bar checks them."""
    tags, props = line.get("tags"), line.get("properties")
    kept = [str(t) for t in tags] if isinstance(tags, list) else []
    pairs = list(props.items())[:library_meta.MAX_PROPERTIES] if isinstance(props, dict) else []
    return {"tags": json.dumps(normalise_tags(kept), ensure_ascii=False),
            "properties": json.dumps({str(k)[:library_meta.MAX_NAME]: str(v)[:library_meta.MAX_VALUE] for k, v in pairs}, ensure_ascii=False)}


def category_for(session: Session, line: dict, space: str) -> int | None:
    name = str(line.get("category") or "").strip()
    return manager.get_or_create_category(session, name, workspace_id=space).id if name else None


def _size(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("a file has a size")
    return value


def _place(value: object, most: float) -> float | None:
    return float(value) if isinstance(value, (int, float)) and math.isfinite(value) and abs(value) <= most else None


class Media(Kind):
    name = "media"
    said = "Library file"
    model = MediaUpload
    binned = False
    heavy = True
    withdraws = True
    returns = True
    folder = "media"

    def changed(self, row: MediaUpload) -> datetime | None:
        return row.updated_at

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        """One a private note or board shows. An older note may show one that was never flagged: seen while unlocked."""
        shown = private_files.shown_privately(session)
        rows = session.execute(select(MediaUpload.id, MediaUpload.filename, MediaUpload.in_private_note))
        return {i: None for i, filename, flagged in rows if flagged or filename in shown}

    def unsure(self, session: Session, names: Any) -> set[int]:
        """An older version could leave a private note's picture unmarked, and while locked nobody can read which: until
        the notebook was opened once with this one (`private_files.seal_legacy`), none is told of."""
        if vault.key() is not None or sync_state.pictures_checked(names.data_dir):
            return set()
        private = session.scalar(select(Entry.id).where(Entry.is_private.is_(True)).limit(1))
        return set(session.scalars(select(MediaUpload.id))) if private is not None else set()

    def record(self, row: MediaUpload) -> dict[str, Any]:
        return {"filename": row.filename, "original_name": row.original_name, "size": row.size_bytes or 0,
                "board_only": bool(row.board_only), "rating": row.rating or 0, "flagged": bool(row.flagged),
                "taken": row.date_taken.isoformat() if row.date_taken else None, "lat": row.gps_lat, "lon": row.gps_lon,
                "caption": (row.caption or "") if row.caption_edited else ""}

    def whole(self, session: Session, names: Any, row: MediaUpload) -> dict[str, Any]:
        return {**self.record(row), **filed(session, row)}

    def values(self, line: dict) -> dict[str, Any]:
        filename, rating = str(line.get("filename") or ""), line.get("rating")
        if not STORED_NAME.fullmatch(filename) or not _SUFFIX.fullmatch(PurePath(filename).suffix):
            raise ValueError("not a name a file is stored under")
        taken, caption = line.get("taken"), str(line.get("caption") or "")[:_LONGEST_CAPTION]
        return {"filename": filename, "original_name": str(line.get("original_name") or filename)[:300], "size_bytes": _size(line.get("size")),
                "board_only": line.get("board_only") is True, "flagged": line.get("flagged") is True,
                "rating": rating if type(rating) is int and 0 <= rating <= 5 else 0,
                "date_taken": datetime.fromisoformat(taken).replace(tzinfo=None) if isinstance(taken, str) else None,
                "gps_lat": _place(line.get("lat"), 90), "gps_lon": _place(line.get("lon"), 180), **filing(line),
                **({"caption": caption, "caption_edited": True} if caption else {})}

    def placed(self, session: Session, line: dict, space: str) -> dict[str, Any]:
        return {"category_id": category_for(session, line, space)}

    def changing(self, row: MediaUpload, values: dict[str, Any]) -> dict[str, Any]:
        """The bytes under a name never change, so a line that gives this row other bytes is not about it."""
        if values["filename"] != row.filename:
            raise ValueError("another file")
        return {"caption": "", "caption_edited": False} if row.caption_edited and "caption" not in values else {}

    def same(self, session: Session, line: dict) -> int | None:
        return session.scalar(select(MediaUpload.id).where(MediaUpload.filename == str(line.get("filename") or "")))

    def words(self, row: MediaUpload) -> str:
        return row.original_name[:200]

    def settled(self, session: Session, names: Any) -> None:
        """A private note that came with this sync may show a picture that was here already."""
        if vault.key() is not None:
            private_files.flag_embedded(session)

    def remove(self, session: Session, names: Any, row: MediaUpload, private: bool) -> bool:
        """Kept while anything here shows it, or while a locked note cannot be asked."""
        used, unread = media_gc.usage_map(session)
        if unread or used.get(row.filename) or row.id in media_gc.chat_ids(session):
            return False
        folder = names.data_dir / self.folder
        if private:
            file_drop.after_commit(session, folder / row.filename)
        else:
            media_gc.to_bin(session, folder, row)
        reading_bin.forget_page_reads(session, "upload", [row.id])
        session.delete(row)
        return True


class Recordings(Kind):
    """A recording: what it is called, its marks, its transcript, and the note it is on. The sound follows
    (`sync_bytes`). The transcript or the marks a later change replaces are kept here as a note."""

    name = "recording"
    said = "recording"
    model = Recording
    heavy = True
    withdraws = True
    folder = "recordings"
    owns = ("note",)

    def ready(self, row: Recording) -> bool:
        return row.state == "saved" and bool(row.filename)

    def changed(self, row: Recording) -> datetime | None:
        return row.updated_at

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        notes = {n.id: n for n in session.execute(select(Entry.id, Entry.client_key, Entry.is_private)
                                                  .where(Entry.id.in_(select(Recording.entry_id))))}
        rows = session.execute(select(Recording.id, Recording.entry_id).where(Recording.entry_id.in_(notes)))
        return {i: None if notes[on].is_private else {"note": note_sid(notes[on], names.device)} for i, on in rows}

    def record(self, row: Recording) -> dict[str, Any]:
        return {"title": row.title, "mime": row.mime, "filename": row.filename, "size": row.size_bytes, "duration": row.duration_ms,
                "peaks": json.loads(row.peaks or "[]"), "markers": json.loads(row.markers or "[]"),
                "segments": transcript.loads(row.segments), "derived": row.derived or "", "recovered": bool(row.recovered),
                "deleted_at": iso(row.deleted_at)}

    def whole(self, session: Session, names: Any, row: Recording) -> dict[str, Any]:
        source = session.get(Recording, row.source_id) if row.source_id is not None else None
        return {**self.record(row), **filed(session, row), "source": names.of("recording", source.id) if source else ""}

    def values(self, line: dict) -> dict[str, Any]:
        filename, mime, length = str(line.get("filename") or ""), str(line.get("mime") or ""), _size(line.get("duration"))
        if recordings.container(mime) != mime or not STORED_NAME.fullmatch(filename) or PurePath(filename).suffix != recordings.CONTAINERS[mime][0]:
            raise ValueError("not a sound this app keeps")
        return {"title": str(line.get("title") or "")[:200], "mime": mime, "filename": filename, "size_bytes": _size(line.get("size")),
                "duration_ms": length, "peaks": recordings.clean_peaks(line.get("peaks")),
                "markers": recordings.clean_markers(line.get("markers"), length or None),
                "segments": transcript.dumps(line.get("segments") or []), "derived": str(line.get("derived") or "")[:16],
                "recovered": line.get("recovered") is True, "state": "saved",
                "deleted_at": clock.naive_utc(when(line.get("deleted_at"))), **filing(line)}

    def placed(self, session: Session, line: dict, space: str) -> dict[str, Any]:
        return {"category_id": category_for(session, line, space)}

    def changing(self, row: Recording, values: dict[str, Any]) -> dict[str, Any]:
        if values["filename"] != row.filename:
            raise ValueError("another sound")
        return {}

    def same(self, session: Session, line: dict) -> int | None:
        return session.scalar(select(Recording.id).where(Recording.filename == str(line.get("filename") or "")))

    def owned_by(self, session: Session, names: Any, line: dict) -> dict[str, int] | None:
        source = names.local("recording", line["source"]) if isinstance(line.get("source"), str) and line["source"] else None
        on = {"entry_id": None, "source_id": source if source is not None and session.get(Recording, source) else None}
        if isinstance(line.get("note"), str):
            note = _find(session, names.device, line["note"])
            return {**on, "entry_id": note.id} if note is not None and not note.is_private else None
        return on

    def words(self, row: Recording) -> str:
        return (row.title or "a recording")[:200]

    def lost(self, session: Session, names: Any, row: Recording, theirs: dict) -> None:
        """What was said and marked, as a note of its own: a second copy of the sound would say nothing new."""
        said, marks = transcript.to_lines(transcript.loads(row.segments)), transcript.marks_of(row)
        if (not said or said == transcript.to_lines(transcript.clean(theirs.get("segments")))) and (
                not marks or json.loads(row.markers or "[]") == theirs.get("markers")):
            return
        marked = transcript.to_lines([{"start": m["at"], "end": m["at"], "text": m.get("note") or "Marked"} for m in marks])
        parts = [f"# {row.title or 'Recording'}, as it was on this computer", "The other computer changed this recording later.", said,
                 f"Marks:\n\n{marked}" if marks else ""]
        with events.acting_as("system:sync"):  # this computer's own words: the others are told of them too
            kept = manager.create_entry(session, "\n\n".join(p for p in parts if p), commit=False, dates=False)
        kept.workspace_id = row.workspace_id or kept.workspace_id

    def remove(self, session: Session, names: Any, row: Recording, private: bool) -> bool:
        """Made private there, so gone from here for good; one only deleted there is in the bin there and here."""
        file_drop.after_commit(session, names.data_dir / self.folder / PurePath(row.filename).name)
        session.delete(row)
        return True
