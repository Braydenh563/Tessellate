"""The files of a note an import finds already here (L-general-4628).

An import skips a note it brought before, so a file that did not come the
first time could never come: here the note stays as it is and only the files
it does not hold are put on it, by their names.
"""

from __future__ import annotations

import mimetypes
import posixpath
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Iterable

from sqlalchemy import select

from tessellate.core import file_drop, sealed_files, vault, zipread
from tessellate.core.database import Attachment, Entry
from tessellate.entry.rows import _restore


def write_files(session, entry, note, uploads_dir: Path) -> int:  # noqa: ANN001
    """Its files, each with its row. How many."""
    uploads_dir.mkdir(parents=True, exist_ok=True)
    for record in note.record.get("attachments") or []:
        data = note.files.get(record.get("file"))
        if data is None:
            continue
        stored = f"{uuid.uuid4().hex}{posixpath.splitext(record['file'])[1][:12].lower()}"
        #: A private space's or private note's file is sealed as it lands (L-world-class-670, L-general-643); locked, this raises.
        file_drop.unless_committed(session, uploads_dir / stored)
        for step in zipread.steps(data):
            sealed_files.append(uploads_dir / stored, step, sealed=sealed_files.wanted_for_note(session, entry))
        attachment = Attachment(entry_id=entry.id, filename=record.get("filename") or record["file"], stored_name=stored, size=len(data),
                                mime=mimetypes.guess_type(stored)[0] or "application/octet-stream")
        _restore(attachment, record, {"id", "workspace_id", "entry_id", "stored_name", "size", "file", "sha1", "sha256"})
        session.add(attachment)
    return len(note.files)


def missing(session, notes: dict) -> dict[int, list[dict]]:  # noqa: ANN001
    """For each `{note id: what the export holds}`, the files it carries that the note does not."""
    ids = [entry_id for entry_id, note in notes.items() if note.files]
    held: dict[int, set[str]] = {}
    for at in range(0, len(ids), 500):
        rows = session.execute(select(Attachment.entry_id, Attachment.filename).where(Attachment.entry_id.in_(ids[at : at + 500])))
        for entry_id, filename in rows:
            held.setdefault(entry_id, set()).add(filename)
    out = {}
    for entry_id in ids:
        note = notes[entry_id]
        records = (note.record or {}).get("attachments") or []
        lost = [r for r in records if r.get("file") in note.files and (r.get("filename") or r["file"]) not in held.get(entry_id, ())]
        if lost:
            out[entry_id] = lost
    return out


def _only(note, lost: list[dict]):  # noqa: ANN001, ANN202
    """The note with these of its files and no others."""
    return replace(note, record={**(note.record or {}), "attachments": lost}, files={r["file"]: note.files[r["file"]] for r in lost})


def put_back(session, existing: dict, keyed: Iterable, uploads_dir: Path | None, said: list[str]) -> dict[int, int]:  # noqa: ANN001
    """Those files, on their notes: how many, by the note's id. `existing` is the id under each key of
    `keyed`'s `(key, note)`. A locked private note is named in `said` instead."""
    done: dict[int, int] = {}
    if uploads_dir is None:
        return done
    notes = {existing[key]: note for key, note in keyed if key in existing}
    for entry_id, lost in missing(session, notes).items():
        entry, note = session.get(Entry, entry_id), notes[entry_id]
        if sealed_files.wanted_for_note(session, entry) and vault.key() is None:
            said.append("A private note is missing files from this export. Unlock private notes, then import again.")
            continue
        done[entry_id] = write_files(session, entry, _only(note, lost), uploads_dir)
        session.commit()
    return done


def beside(session, entry, note, uploads_dir, *, back: bool = False) -> tuple[int, list[int]]:  # noqa: ANN001
    """What comes with a note: its files and its reminders. `(files kept, reminder ids)`. `back`: it came out of the bin,
    with those it had."""
    from tessellate.entry import import_bin
    from tessellate.repo import reminders as reminder_repo

    files, due, here = note.files if uploads_dir is not None else {}, note.due, []
    if files or due:
        session.flush()  # the id the attachment rows and the reminders point at
    if back:
        here, due = import_bin.reminders(session, entry, due)
        lost = missing(session, {entry.id: note}).get(entry.id, []) if files else []
        note = _only(note, lost)
    if files and note.files:
        write_files(session, entry, note, uploads_dir)
    return len(files), here + [reminder_repo.create(session, entry_id=entry.id, **one).id for one in due]
