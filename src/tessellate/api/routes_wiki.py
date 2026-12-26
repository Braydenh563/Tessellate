"""The `[[name]]` routes: rewriting the links a rename left behind (a note, board, map or
document) and saying why a name found nothing. One small router, so neither the notes'
nor the documents' router grows for what both share (entry/wiki_names.py)."""

from __future__ import annotations


from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from tessellate.entry.schemas import WikiRenameIn, WikiUndoIn
from tessellate.core.database import MediaUpload
from tessellate.core.deps import get_or_404, get_session
from tessellate.entry import manager_text, manager_wiki, media_names, wiki_names
from tessellate.repo import notes as notes_repo
from tessellate.repo.content import BOARDS, DOCUMENTS, FILES, NOTES, RECORDINGS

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
    new = manager_wiki.opening_name(manager_text.readable_content(entry))
    return _answer(session, body, new, entry)


@router.post("/documents/{document_id}/wiki-rename")
def document_wiki_rename(document_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    """The same for a renamed document (audit 1222 b2)."""
    document = DOCUMENTS.writable(session, document_id)
    new = (document.title or "").strip()
    return _answer(session, body, new, document)


def _shown(session: Session, body: WikiRenameIn, kind: str, item) -> dict:  # noqa: ANN001
    """The same for what is shown by name, `![[photo.png]]` (`media_names`, L-general-3329)."""
    if body.preview:
        return media_names.offer(session, body.old, item)
    done = media_names.rewrite(session, kind, body.old, item)
    if done is None:
        raise HTTPException(status_code=422, detail="Those links can't be rewritten to that name.")
    return done


@router.post("/recordings/{recording_id}/wiki-rename")
def recording_wiki_rename(recording_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    return _shown(session, body, "recording", RECORDINGS.writable(session, recording_id))


@router.post("/files/{attachment_id}/wiki-rename")
def file_wiki_rename(attachment_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    return _shown(session, body, "attachment", FILES.writable(session, attachment_id))


@router.post("/media/{upload_id}/wiki-rename")
def media_wiki_rename(upload_id: int, body: WikiRenameIn, session: Session = Depends(get_session)) -> dict:
    return _shown(session, body, "media", get_or_404(session, MediaUpload, upload_id, "That upload could not be found."))


@router.post("/entries/wiki/undo")
def wiki_undo(body: WikiUndoIn, session: Session = Depends(get_session)) -> dict:
    """Put back every note and document one rewrite changed, in one go."""
    return wiki_names.undo(
        session,
        [(row.id, row.revision_id, row.wrote) for row in body.notes],
        [(row.id, row.revision_id, row.wrote) for row in body.documents],
    )


@router.get("/entries/wiki/missing")
def wiki_missing(name: str = Query(max_length=200), session: Session = Depends(get_session)) -> dict:
    """Why a `[[name]]` found nothing: in the bin, or private notes are locked."""
    return wiki_names.missing(session, name)
