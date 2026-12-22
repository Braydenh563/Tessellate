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
from tessellate.core.database import Document, Entry
from tessellate.core.database_base import utcnow
from tessellate.core.deps import get_session
from tessellate.entry import manager_text
from tessellate.entry.manager import entries_for_document
from tessellate.repo import documents as document_repo

router = APIRouter(prefix="/documents", tags=["documents"])

#: Newer notes read, newest first, and the notes rarity is measured over.
CANDIDATES = 500
CORPUS = 5000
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
            out = newer_notes.find(document.title, document.content, fresh, _notes(session, CORPUS, here), limit=SHOWN)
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
