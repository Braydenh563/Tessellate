"""The Connections block and a note's link routes (create, remove, retype, reason, generate a reason).

Split out of routes_entries.py (K24); mounted in app.py beside that module's router. What the
Connections block reads is `entry_service.connections` (decision 55); this route adds the text-only
references and the names, and shapes the total.
"""

from __future__ import annotations

import logging
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from tessellate.ai import librarian, model_errors
from tessellate.ai.provider import ProviderError
from tessellate.api import library_offers
from tessellate.api.routes_entries import (
    LinkBody,
    LinkPatchBody,
    LinkReasonBody,
    _existing_entry,
    _refuse_while_sealed,
)
from tessellate.api.entry_out import to_out
from tessellate.ai import kept_numbers_store
from tessellate.api.routes_entities import names_in_note
from tessellate.api.routes_entries_refs import _reference_rows
from tessellate.entry.schemas import EntryOut
from tessellate.core import companion_events, deps
from tessellate.core.config import on_users_clock, user_now
from tessellate.core.deps import get_session
from tessellate.entry import again, manager_links
from tessellate.entry import service as entry_service
from tessellate.entry import manager_text
from tessellate.repo import relations as relations_repo
from tessellate.repo.content import NOTES
from tessellate.repo import notes as notes_repo
from tessellate.repo import visible_notes

logger = logging.getLogger("tessellate.api.entries")

router = APIRouter(tags=["entries"], prefix="/entries")


@router.get("/{entry_id}/connections")
def entry_connections(
    entry_id: int, limit: int = Query(100, ge=1, le=2000), session: Session = Depends(get_session)
) -> dict:
    """Everything this note is joined to, in one place and grouped by kind.

    Asked for by way of Kortex's Connections block: *"I should be able to
    seamlessly utilise, flick, link, manage, create and search between
    multiple features"*. Every one of these joins already existed in the
    database: `EntryLink` both ways, `DocumentLink`, `WhiteboardNode`,
    `/media/<name>` references in the body, but each was surfaced (if at
    all) somewhere different: links as chips on the card, documents as a
    separate list, boards nowhere at all. A note could be on three boards
    and referenced by two documents and show none of it.

    Direction is kept, not merged. "This note points at that one" and "that
    one points at this" are different facts, and a merged list can state
    neither.
    """
    entry = _existing_entry(session, entry_id)
    found = entry_service.connections(session, entry, _reference_rows(session, entry))
    total = sum(len(rows) for rows in found.values())
    # A hub note at 650 notes sent 602 incoming rows (190 KB, L-general-120):
    # each direction is cut at `limit`, `total` and `more` still say the whole.
    more = {k: max(0, len(found[k]) - limit) for k in ("outgoing", "incoming")}
    for k in more:
        found[k] = found[k][:limit]
    names = names_in_note(session, entry)
    return {
        **found,
        #: B4: the names it says, each opening its person or project page.
        "names": names,
        "same_person": entry_service.same_person_rows(session, entry, names, found),
        #: The numbers the person keeps that this note holds a reading of ("5k" 31:55), each opening its sheet.
        "numbers": kept_numbers_store.in_note(session, entry_id),
        "total": total,
        "more": more,
    }


@router.post("/moved/not-now")
def not_the_same_thing(body: library_offers.NotNow) -> dict:
    """These two notes are about two things (`api/moved_out.py`), or are not with `undo`."""
    return library_offers.keep_back(body)


#: The newest notes holding the name's word that are read for it.
AGAIN_LIMIT = 4_000


@router.get("/{entry_id}/again")
def written_again(entry_id: int, session: Session = Depends(get_session)) -> dict:
    """The notes of the same name as this one ("Kiln log 5" of nine), oldest first, their rhythm and the next one's
    start (`entry/again.py`). `count` 0 when it is a note of its own, or a private one: its name is not matched."""
    entry = _existing_entry(session, entry_id)
    content = "" if entry.is_private or entry.is_deleted or entry.is_draft else entry.content
    word = again.word_to_find(again.name_of(manager_text.display_title(content)))
    found = again.gather(content, visible_notes.named_with(session, word, limit=AGAIN_LIMIT), least=2) if word else None
    at = next((i for i, row in enumerate(found.rows) if row[0] == entry_id), None) if found else None
    if at is None:
        return {"count": 0}
    since = _since(session, found.rows, at, content)
    if len(found.rows) < again.LEAST:
        return {"count": 0, **since}
    settings = deps.get_config()
    days = [on_users_clock(settings, when.replace(tzinfo=timezone.utc)).date() for _, _, when in found.rows]
    first = max(0, min(at - again.SHOWN // 2, len(found.rows) - again.SHOWN))
    return {
        **since,
        "label": found.label,
        "count": len(found.rows),
        "at": at + 1,
        "first": first + 1,
        "rhythm": again.rhythm(days),
        "items": [{"id": i, "title": title, "created_at": when} for i, title, when in found.rows[first : first + again.SHOWN]],
        "next": {"title": again.next_title(found, user_now(settings).date()), "body": again.headings(visible_notes.content_of(session, found.rows[-1][0]) or "")},
    }


def _since(session: Session, rows: list[tuple], at: int, content: str) -> dict:
    """What this note's readings say changed since the one before it (L-world-class-6700), else nothing."""
    before = again.previous(rows, at)
    if before is None:
        return {}
    changes = again.since(visible_notes.content_of(session, rows[before][0]) or "", content)
    return {"since": {"id": rows[before][0], "title": rows[before][1], "changes": changes}} if changes else {}


@router.post("/{entry_id}/links", response_model=EntryOut)
def create_link(
    entry_id: int, body: LinkBody, session: Session = Depends(get_session)
) -> EntryOut:
    source = NOTES.writable(session, entry_id)
    # A binned target would leave an edge to an invisible note until purge (409).
    target = NOTES.writable(session, body.target_id)
    # A link would put a private note's presence on a plain note's chip (and
    # the reverse), so while the vault is locked either end refuses it (W3 A11).
    _refuse_while_sealed(source)
    _refuse_while_sealed(target)
    if body.link_type and not manager_links.is_link_type(session, body.link_type):
        # "SUPPORTS " is the kind "supports"; a real typo still costs the label, not the link (test_link_types).
        body.link_type = body.link_type.strip().lower()
    link = manager_links.create_link(
        session, source, target, reason=body.reason, link_type=body.link_type,
        reason_confidence=body.reason_confidence, props=body.props,
    )
    if link is None:
        # Three refusals share one return value, so the message names the one
        # that actually applies: "already linked" on a draft/note pair would
        # send someone hunting for a link that was never allowed to exist.
        if bool(source.is_draft) != bool(target.is_draft):
            raise HTTPException(
                status_code=400,
                detail="A draft can't be linked to a saved note. Save the draft first.",
            )
        raise HTTPException(
            status_code=400, detail="Those notes are already linked, or you tried to link a note to itself."
        )
    companion_events.record("notes_linked")
    return to_out(session, source)


@router.delete("/{entry_id}/links/{link_id}", response_model=EntryOut)
def delete_link(
    entry_id: int, link_id: int, session: Session = Depends(get_session)
) -> EntryOut:
    entry = NOTES.writable(session, entry_id)
    link = relations_repo.get_for_note(session, entry.id, link_id)
    manager_links.delete_link(session, link)
    return to_out(session, entry)


@router.patch("/{entry_id}/links/{link_id}", response_model=EntryOut)
def patch_link(
    entry_id: int, link_id: int, body: LinkPatchBody, session: Session = Depends(get_session)
) -> EntryOut:
    """Change a link's type (GRAPH_PLAN KG9), its properties (KG3) or its
    direction (INBOX 693)."""
    entry = NOTES.writable(session, entry_id)
    link = relations_repo.get_for_note(session, entry.id, link_id)
    sent = body.model_fields_set
    if "link_type" in sent:
        if body.link_type is not None and not manager_links.is_link_type(session, body.link_type):
            raise HTTPException(status_code=422, detail="That isn't a kind of link this notebook knows.")
        manager_links.set_link_type(session, link, body.link_type)
    if "props" in sent:
        manager_links.set_link_props(session, link, body.props)
    if "two_way" in sent:
        manager_links.set_link_two_way(session, link, body.two_way)
    return to_out(session, entry)


@router.put("/{entry_id}/links/{link_id}/reason", response_model=EntryOut)
def update_link_reason(
    entry_id: int, link_id: int, body: LinkReasonBody, session: Session = Depends(get_session)
) -> EntryOut:
    """Add, edit, or clear a link's reason by hand, whether it started
    with none, one somebody typed, or one `create_link` deduced on its own.
    """
    entry = NOTES.writable(session, entry_id)
    link = relations_repo.get_for_note(session, entry.id, link_id)
    try:
        manager_links.set_link_reason(session, link, body.reason)
        return to_out(session, entry)
    except Exception:
        # The exception text can carry paths or content; only the log gets it
        # (see test_removing_a_model_never_returns_the_filesystem_path).
        logger.error("Failed to update link reason", exc_info=True)
        raise HTTPException(status_code=500, detail="Couldn't save that reason.") from None


@router.post("/{entry_id}/links/{link_id}/generate-reason")
def generate_link_reason_endpoint(
    entry_id: int, link_id: int, session: Session = Depends(get_session)
) -> dict:
    """Ask the model to generate a specific reason why these two notes are connected."""
    entry = NOTES.writable(session, entry_id)
    link = relations_repo.get_for_note(session, entry.id, link_id)

    source = notes_repo.find(session, link.source_entry_id)
    target = notes_repo.find(session, link.target_entry_id)
    if not source or not target:
        raise HTTPException(status_code=404, detail="Those notes could not be found.")
    # Same boundary generate-title and remove-title enforce: a private note's
    # decrypted text must never reach the model. Every other AI-facing read
    # path in this codebase (search, embeddings, janitor, chat linking...)
    # excludes is_private notes for the same reason.
    if source.is_private or target.is_private:
        raise HTTPException(
            status_code=400, detail="Make both notes readable first: private notes can't be sent to the AI."
        )

    try:
        reason = librarian.generate_link_reason(
            manager_text.readable_content(source),
            manager_text.readable_content(target),
            deps.get_model_manager(),
            deps.get_ollama(),
        )
        return {"reason": reason}
    except ProviderError as exc:
        #: A model that is not answering is not a bug: 503, one plain line, one warning, no traceback (L-general-124).
        raise model_errors.refuse(exc, "link reason") from None
    except Exception:
        logger.error("Failed to generate link reason", exc_info=True)
        raise HTTPException(status_code=500, detail="Couldn't generate a reason right now.") from None
