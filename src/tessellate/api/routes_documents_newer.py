""""Since you wrote this" over HTTP (`ai/newer_notes.py`): the notes newer than a document that bear on it.

`GET /documents/{id}/newer` writes nothing. The mark it reads from is the day the page was made, until the person says
they are caught up; the document's text and its date are never touched by either answer, so marking costs no revision,
no conflict and no move to the top of the list. Private notes are never read, open vault or not: an offer can be quoted
into the page, and a page is not sealed.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import newer_notes
from tessellate.ai.embeddings import vector_from_blob
from tessellate.core.database import Document, EmbeddingRecord, Entry
from tessellate.core.database_base import utcnow
from tessellate.core.deps import get_embeddings, get_session
from tessellate.entry import manager_text
from tessellate.entry.manager import entries_for_document
from tessellate.repo import documents as document_repo

router = APIRouter(prefix="/documents", tags=["documents"])

#: Newer notes read, newest first.
CANDIDATES = 500
#: Offers shown at once, and how many dismissed ones are remembered per page.
SHOWN = 8
REMEMBERED = 500
#: Pages of prose. A code file shares words with notes by accident.
PROSE = frozenset({"md", "txt"})


class NewerMark(BaseModel):
    #: "I have read what there is": nothing older than now is offered again.
    seen: bool = False
    #: Notes that are not about this page.
    skip: list[int] = Field(default_factory=list, max_length=SHOWN * 4)
    #: The two undos: notes to offer again, and the mark to go back to ("" is none).
    unskip: list[int] = Field(default_factory=list, max_length=SHOWN * 4)
    at: str | None = Field(default=None, max_length=40)


def _state(document: Document) -> dict:
    try:
        held = json.loads(document.newer_state or "{}")
    except ValueError:
        held = {}
    return held if isinstance(held, dict) else {}


def _naive_utc(at: datetime) -> datetime:
    """Rows' times come back naive (UTC); a stored mark carries its zone."""
    return at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at


def _since(document: Document) -> datetime:
    try:
        return _naive_utc(datetime.fromisoformat(_state(document)["at"]))
    except (KeyError, TypeError, ValueError):
        return _naive_utc(document.created_at)


def _notes(session: Session, limit: int, *where) -> list[newer_notes.Note]:  # noqa: ANN002
    rows = session.scalars(
        select(Entry)
        .where(Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.is_board.is_(False), Entry.is_draft.is_not(True), Entry.archived_at.is_(None), *where)
        .order_by(Entry.created_at.desc())
        .limit(limit)
    )
    return [newer_notes.Note(id=row.id, text=manager_text.readable_content(row), made=row.created_at) for row in rows]


#: The page's lines already embedded, so opening it again costs nothing.
_LINES: dict[str, object] = {}
_LINES_HELD = 2000


def _unit(vector):  # noqa: ANN001, ANN202
    import numpy as np

    norm = float(np.linalg.norm(vector)) if vector is not None else 0.0
    return vector / norm if norm else None


def _meaning(session: Session, ids: list[int]) -> newer_notes.Meaning | None:
    """The stored search vectors, when the built-in model is loaded; its threshold holds for no other."""
    service = get_embeddings()
    if not ids or not service.is_ready():
        return None
    backend = service.backend_id()
    if not backend.endswith(f":{newer_notes.MODEL}") or backend.startswith("ollama:"):
        return None
    rows = session.execute(
        select(EmbeddingRecord.entry_id, EmbeddingRecord.embedding).where(
            EmbeddingRecord.model_version == backend, EmbeddingRecord.entry_id.in_(ids)
        )
    )
    vectors = {i: _unit(vector_from_blob(blob)) for i, blob in rows}

    def embed(line: str):  # noqa: ANN202
        if line not in _LINES:
            vector = _unit(service.embed_text(line))
            if vector is None:
                return None
            if len(_LINES) >= _LINES_HELD:
                _LINES.pop(next(iter(_LINES)))
            _LINES[line] = vector
        return _LINES[line]

    return newer_notes.Meaning({i: v for i, v in vectors.items() if v is not None}, embed)


@router.get("/{document_id}/newer")
def newer(document_id: int, session: Session = Depends(get_session)) -> dict:
    document = document_repo.get(session, document_id)
    since = _since(document)
    out: list[newer_notes.Offer] = []
    if document.file_type in PROSE:
        skip = {int(i) for i in _state(document).get("skip", [])}
        skip.update(entry.id for entry in entries_for_document(session, document.id))
        #: The page's own space, whatever the request names: "All spaces" would otherwise bring another's notes to it.
        here = Entry.workspace_id == document.workspace_id
        fresh = [n for n in _notes(session, CANDIDATES, here, Entry.created_at > since) if n.id not in skip]
        if fresh:
            #: Only notes that share a name with the page are compared, so most opens embed nothing.
            near = [n.id for n in fresh if newer_notes.shares_a_name(n.text, document.title, document.content)]
            out = newer_notes.find(document.title, document.content, fresh, _meaning(session, near), limit=SHOWN)
    return {
        "since": since.replace(tzinfo=timezone.utc).isoformat(),
        "notes": [
            {
                "id": o.id,
                "title": o.title,
                "made": o.made.replace(tzinfo=timezone.utc).isoformat(),
                "section": o.section,
                "nth": o.nth,
                "shared": o.shared,
                "quote": o.quote,
                "link": o.link,
                "stamp": o.stamp,
            }
            for o in out
        ],
    }


@router.post("/{document_id}/newer")
def mark_newer(document_id: int, body: NewerMark, session: Session = Depends(get_session)) -> dict:
    document = document_repo.get(session, document_id)
    state = _state(document)
    was = str(state.get("at", ""))
    if body.seen:
        state["at"] = utcnow().isoformat()
    elif body.at is not None:
        state["at"] = body.at  # read back by `_since`, which ignores anything that is not a time
    kept = [i for i in state.get("skip", []) if i not in body.unskip]
    state["skip"] = (kept + body.skip)[-REMEMBERED:]
    document.newer_state = json.dumps(state)
    session.commit()
    return {"ok": True, "was": was}
