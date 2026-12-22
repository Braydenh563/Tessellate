"""The `[[name]]` routes: rewriting the links a rename left behind (a note, board, map or
document) and saying why a name found nothing. One small router, so neither the notes'
nor the documents' router grows for what both share (entry/wiki_names.py)."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from tessellate.api.schemas import WikiRenameIn
from tessellate.core.deps import get_session
from tessellate.entry import manager_text, wiki_names
from tessellate.repo import notes as notes_repo
from tessellate.repo.content import BOARDS, DOCUMENTS, NOTES

router = APIRouter(tags=["links"])


def _nameable(name: str) -> bool:
    return bool(name) and len(name) <= 120 and "]" not in name and "[" not in name


def _answer(session: Session, body: WikiRenameIn, new: str, kind: str, item_id: int) -> dict:
    if body.preview:
        found = wiki_names.offer(session, body.old, new, kind=kind, item_id=item_id)
        return found or {"old": body.old, "new": new, "notes": 0, "documents": 0}
    return wiki_names.rewrite(session, body.old, new, kind=kind, item_id=item_id)


@router.post("/entries/{entry_id}/wiki-rename")
def wiki_rename(entry_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    """Rewrite `[[old]]` as this note's, board's or map's current name wherever
    the old one is still written (GRAPH_PLAN 518; offered by the edit that
    renamed it). `preview` counts them instead."""
    #: The notes' store answers for anything not live (a binned one is a 409, not a 404).
    row = next(iter(notes_repo.live_by_ids(session, [entry_id])), None)
    entry = (BOARDS if row is not None and row.is_board else NOTES).writable(session, entry_id)
    first = (manager_text.readable_content(entry) or "").strip().split("\n", 1)[0]
    new = re.sub(r"^\s{0,3}#{1,6}\s+", "", first).strip()
    if not _nameable(new):
        raise HTTPException(status_code=422, detail="This note's first line can't be a [[name]].")
    return _answer(session, body, new, "board" if entry.is_board else "note", entry.id)


@router.post("/documents/{document_id}/wiki-rename")
def document_wiki_rename(document_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    """The same for a renamed document (audit 1222 b2)."""
    document = DOCUMENTS.writable(session, document_id)
    new = (document.title or "").strip()
    if not _nameable(new):
        raise HTTPException(status_code=422, detail="This title can't be a [[name]].")
    return _answer(session, body, new, "document", document.id)


@router.get("/entries/wiki/missing")
def wiki_missing(name: str = Query(max_length=200), session: Session = Depends(get_session)) -> dict:
    """Why a `[[name]]` found nothing: in the bin, or private notes are locked."""
    return wiki_names.missing(session, name)
