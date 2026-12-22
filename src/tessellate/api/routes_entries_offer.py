"""Answer the filing offer on a note's card (L-general-604): take or dismiss its title or one of its links, or undo either.

Split out of routes_entries.py (its size cap); mounted beside that module's router. A taken title is a save through
that module's `_save_entry`; the record itself is `entry/filing_offer`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tessellate.api import entry_out
from tessellate.api.edit_conflicts import one_save_at_a_time
from tessellate.api.routes_entries import _save_entry
from tessellate.api.schemas import EntryOut, EntryUpdate
from tessellate.core.database import Entry
from tessellate.core.deps import get_session
from tessellate.entry import filing_choices as filing_choices_of
from tessellate.entry import filing_offer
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
    for part in ids.split(",")[:CHOICE_IDS]:
        if part.strip().isdecimal() and (entry := session.get(Entry, int(part))) is not None:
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
