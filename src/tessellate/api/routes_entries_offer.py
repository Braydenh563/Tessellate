"""Answer what a note's card shows beside its text: the filing offer (L-general-604), its title or one of its links taken
or dismissed, and a plan or promise in it marked done or open again (L-chat-7963).

Split out of routes_entries.py (its size cap); mounted beside that module's router. A taken title is a save through
that module's `_save_entry`; the record itself is `entry/filing_offer`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import one_tick
from tessellate.api import entry_out
from tessellate.core.save_lock import one_save_at_a_time
from tessellate.api.routes_entries import _save_entry
from tessellate.entry.schemas import EntryOut, EntryUpdate
from tessellate.core.deps import get_session
from tessellate.entry import filing_choices as filing_choices_of
from tessellate.entry import filing_offer
from tessellate.repo import notes as notes_repo
from tessellate.repo.content import NOTES

router = APIRouter(tags=["entries"], prefix="/entries")

#: The most cards one read answers.
CHOICE_IDS = 100


class FilingOfferBody(BaseModel):
    """One answer to the filing offer (L-general-604): take or dismiss its title, or one of its links."""

    take_title: bool = False
    drop_title: bool = False
    #: An Undo: offer the title again, taking a taken title's heading back out of the note.
    restore_title: bool = False
    take_link: int | None = None
    drop_link: int | None = None
    #: An Undo: offer the link again; `unlink` removes the link a take made.
    restore_link: int | None = None
    unlink: bool = False


@router.get("/filing-offer/choices")
def filing_choices(ids: str, session: Session = Depends(get_session)) -> dict:
    """The one-press categories for the cards that wait (`service.card_choices`), keyed by note id: the
    cards of one draw are one read. A note that is not waiting has no key. Writes nothing."""
    out: dict[str, dict] = {}
    asked = [int(part) for part in ids.split(",")[:CHOICE_IDS] if part.strip().isdecimal()]
    for entry in notes_repo.by_ids(session, asked):
        found = filing_choices_of.card_choices(session, entry)
        if found:
            out[str(entry.id)] = found
    return out


@router.post("/{entry_id}/filing-offer", response_model=EntryOut)
def answer_filing_offer(
    entry_id: int, body: FilingOfferBody, response: Response, session: Session = Depends(get_session)
) -> EntryOut:
    """Take or dismiss part of what filing offered (`filing_offer.answer`). A
    taken title is a save like any other (`_save_entry`: history, index,
    the save lock), its first line the heading."""
    entry = NOTES.writable(session, entry_id)
    content = filing_offer.titled(entry) if body.take_title else filing_offer.untitled(entry) if body.restore_title else None
    if content is not None:
        with one_save_at_a_time("entry", entry_id):
            _save_entry(session, entry_id, EntryUpdate(content=content), response, None)
        entry = NOTES.writable(session, entry_id)
    filing_offer.answer(
        session, entry, drop_title=body.take_title or body.drop_title, restore_title=body.restore_title,
        take_link=body.take_link, drop_link=body.drop_link, restore_link=body.restore_link, unlink=body.unlink,
    )
    return entry_out.to_out(session, entry)


class JobBody(BaseModel):
    """A sentence of the note that is a job, and whether it is done."""

    words: str = Field(min_length=1, max_length=2000)
    done: bool


@router.post("/{entry_id}/job", response_model=EntryOut)
def mark_job(entry_id: int, body: JobBody, session: Session = Depends(get_session)) -> EntryOut:
    """A plan or promise the note says, done or open again wherever it shows (`ai/one_tick.py`)."""
    entry = NOTES.writable(session, entry_id)
    if not one_tick.says(entry, body.words):
        raise HTTPException(status_code=404, detail="That is no longer in the note.")
    one_tick.mark(session, entry_id, body.words, body.done)
    return entry_out.to_out(session, entry)
