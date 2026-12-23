"""What a map's card stands for, once a folder is in (LEDGER L-general-6200).

A card points at a document, a file or a saved link by its number, and the numbers here are new. Notes are mapped as the
map is hung (`export_folder._fix_object_links`); these are written after the notes, so their cards wait for this pass. A
card whose thing did not come points at nothing, never at whatever has its old number here.
"""

from __future__ import annotations

import json

from sqlalchemy import select

from tessellate.core.database import Attachment, WhiteboardObject
from tessellate.entry.rows import _keep_updated
from tessellate.entry.sync_refs import KINDS, loads


def _files(session, notes: list, idmap: dict) -> dict[int, int]:  # noqa: ANN001
    """Old number to new of every file the notes brought, or had here already, by its name in its note."""
    new = {}
    for note in notes:
        carried = [r for r in note.record.get("attachments") or [] if isinstance(r.get("id"), int)]
        if carried:
            held = dict(session.execute(select(Attachment.filename, Attachment.id).where(Attachment.entry_id == idmap.get(note.record.get("id")))).all())
            new.update({r["id"]: held.get(r.get("filename") or r["file"]) for r in carried})
    return new


def point(landing, maps: list, notes: list, idmap: dict, same: bool) -> None:  # noqa: ANN001
    """`maps`: each board made and its record. `same`: a copy of this notebook, so a number not in it may still be
    the thing's own."""
    session, files = landing.session, None
    for board, record in maps:
        shapes = [s for s in record["canvas"].get("objects") or [] if s.get("kind") in KINDS and isinstance(loads(s.get("data")).get("ref_id"), int)]
        if not shapes:
            continue
        times = {(s["kind"], loads(s["data"])["ref_id"]): s for s in shapes}
        for row in session.scalars(select(WhiteboardObject).where(WhiteboardObject.board_id == board.id, WhiteboardObject.kind.in_(KINDS))):
            data = loads(row.data)
            old = data.pop("ref_id", None)
            if old is None:
                continue
            if row.kind == "file" and files is None:
                files = _files(session, notes, idmap)
            here = (files if row.kind == "file" else landing.new[row.kind]).get(old)
            if here is None and same and session.get(KINDS[row.kind][1], old) is not None:
                here = old
            if here is None:
                landing.said.append(f"board {board.id}: a map card for {row.kind} {old}, which is not in the folder")
            row.data = json.dumps(data if here is None else {**data, "ref_id": here})
            _keep_updated(row, times.get((row.kind, old), {}))
