"""The `[[name]]` routes: rewriting the links a rename left behind (a note, board, map or
document) and saying why a name found nothing. One small router, so neither the notes'
nor the documents' router grows for what both share (entry/wiki_names.py)."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from tessellate.api.schemas import WikiRenameIn, WikiUndoIn
from tessellate.core.deps import get_session
from tessellate.entry import manager_text, wiki_names
from tessellate.repo import notes as notes_repo
from tessellate.repo.content import BOARDS, DOCUMENTS, NOTES

router = APIRouter(tags=["links"])


def _answer(session: Session, body: WikiRenameIn, new: str, item) -> dict:  # noqa: ANN001
    if body.preview:
        found = wiki_names.offer(session, body.old, new, item)
        return found or {"old": body.old, "new": new, "notes": 0, "documents": 0}
    done = wiki_names.rewrite(session, body.old, new, item)
    if done is None:
        raise HTTPException(status_code=422, detail="Those links can't be rewritten to that name.")
    return done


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
    return _answer(session, body, new, entry)


@router.post("/documents/{document_id}/wiki-rename")
def document_wiki_rename(document_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    """The same for a renamed document (audit 1222 b2)."""
    document = DOCUMENTS.writable(session, document_id)
    new = (document.title or "").strip()
    return _answer(session, body, new, document)


@router.post("/entries/wiki/undo")
def wiki_undo(body: WikiUndoIn, session: Session = Depends(get_session)) -> dict:
    """Put back every note and document one rewrite changed, in one go."""
    return wiki_names.undo(
        session,
        [(row.id, row.revision_id) for row in body.notes],
        [(row.id, row.revision_id) for row in body.documents],
    )


@router.get("/entries/wiki/missing")
def wiki_missing(name: str = Query(max_length=200), session: Session = Depends(get_session)) -> dict:
    """Why a `[[name]]` found nothing: in the bin, or private notes are locked."""
    return wiki_names.missing(session, name)
