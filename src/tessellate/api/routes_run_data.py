"""What a code file's run may read of the notebook (L-documents-2685): one CSV
document, or the notes with one tag, picked by the person for one run.

The sandbox a run lives in has no fetch and no storage (`run_sandbox.py`), and
keeps none: the app asks here, and hands the answer over with the run. So this
is the one place that decides what a script can see, and it leaves out every
private note and document and everything in a private space, whether the vault
is open or not: a script's output can be copied, saved and shared.
"""

from __future__ import annotations

import json
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from tessellate.core.deps import get_session
from tessellate.entry import manager, manager_text
from tessellate.entry.properties import strip as strip_properties
from tessellate.repo import run_data

router = APIRouter(prefix="/documents/run-data", tags=["documents"])

#: One run's data, in characters: the frame, the worker and the runtime each hold a copy.
MAX_CHARS = 2_000_000
MAX_TITLE = 120


@router.get("/choices")
def choices(limit: int = Query(2000, ge=1, le=5000), session: Session = Depends(get_session)) -> dict:
    """The CSV documents and tags to pick from, up to `limit` of each (the newest files, the most used tags); a tag that only private notes carry is not named."""
    counts: Counter[str] = Counter()
    for _id, tags in run_data.open_note_tags(session):
        counts.update(set(manager.tags_from_json(tags)))
    return {
        "csv": [{"id": d.id, "title": d.title} for d in run_data.open_csv(session)[:limit]],
        "tags": [{"name": name, "notes": n} for name, n in sorted(counts.items(), key=lambda row: (-row[1], row[0].casefold()))[:limit]],
    }


@router.get("/csv/{document_id}")
def csv_text(document_id: int, session: Session = Depends(get_session)) -> dict:
    document = next((d for d in run_data.open_csv(session) if d.id == document_id), None)
    if document is None:
        raise HTTPException(status_code=404, detail="That file can’t be used in a run: it is private, in the bin or gone.")
    if len(document.content or "") > MAX_CHARS:
        raise HTTPException(status_code=413, detail=f"That file is too large for a run: the limit is {MAX_CHARS // 1_000_000} MB.")
    return {"title": document.title, "content": document.content or ""}


def _note(entry) -> dict:  # noqa: ANN001
    text = strip_properties(manager_text.readable_content(entry)).strip()
    title = manager_text.extract_title(text) or next(iter(text.splitlines()), "")
    return {
        "title": title.strip()[:MAX_TITLE] or "Untitled",
        "text": text,
        "tags": manager.entry_tags(entry),
        "date": entry.created_at.date().isoformat(),
    }


@router.get("/notes")
def tagged_notes(tag: str = Query(min_length=1, max_length=120), session: Session = Depends(get_session)) -> dict:
    """The notes with a tag, oldest first, up to the limit; `left_out` counts the rest."""
    wanted = tag.casefold()
    ids = [
        note_id
        for note_id, tags in run_data.open_note_tags(session)
        if any(name.casefold() == wanted for name in manager.tags_from_json(tags))
    ]
    notes: list[dict] = []
    size = left_out = 0
    for entry in run_data.open_notes(session, ids):
        note = _note(entry)
        size += len(json.dumps(note, ensure_ascii=False))
        if size > MAX_CHARS:
            left_out += 1
        else:
            notes.append(note)
    return {"tag": tag, "notes": notes, "left_out": left_out}
