"""The meeting-prep brief of a reminder, out of routes_reminders.py for its size cap (L-general-11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from tessellate.ai import promises, reminder_detail
from tessellate.ai.promises_read import names_somebody, who_key
from tessellate.api.routes_reminders import _existing, _notice
from tessellate.core.deps import get_session
from tessellate.entry import people, people_names
from tessellate.entry.manager_text import extract_title, plain_label, readable_content
from tessellate.entry.properties import strip as strip_properties
from tessellate.repo import promises as promise_rows

router = APIRouter(prefix="/reminders", tags=["reminders"])

#: How many notes a brief lists: a glance before a meeting, not a search.
BRIEF_NOTES = 5


@router.get("/{reminder_id}/brief")
def reminder_brief(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """The meeting-prep brief (L-general-11): the people and topics the
    reminder's words name (the notebook's entities, by name or alias, whole
    words) and the newest visible notes naming them. A private space's
    reminder briefs nothing, as its notice says nothing (INBOX 1727).
    What is open with them is `reminder_promises`, asked beside this: the
    toast waits a moment for each, and one must not cost it the other."""
    reminder = _existing(session, reminder_id)
    if _notice(session, reminder) is not None:
        return {"names": [], "notes": []}
    from tessellate.repo import entities as entities_repo

    named = _named_in(reminder.text, entities_repo.unmerged(session))
    found = entities_repo.newest_notes_naming(
        session, [e.id for e in named], reminder.workspace_id, reminder.entry_id, BRIEF_NOTES
    )
    out = []
    for entry, _ in found:
        text = strip_properties(readable_content(entry))
        out.append({"id": entry.id, "title": extract_title(text) or plain_label(text, 60), "updated_at": entry.updated_at.isoformat()})
    #: Only names a listed note names: one whose notes are all hidden is not said.
    shown = {entity_id for _, ids in found for entity_id in ids}
    return {"names": [entity.name for entity in named if entity.id in shown], "notes": out}


@router.get("/{reminder_id}/brief/promises")
def reminder_promises(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """What is open between the person and anybody the reminder names (`ai/promises.py`), from the notes of the
    reminder's own space. The ledger is only worked out for a reminder with somebody in it."""
    reminder = _existing(session, reminder_id)
    known = frozenset(who_key(name) for name in promise_rows.people(session))
    if _notice(session, reminder) is not None or not names_somebody(reminder.text, known):
        return {"names": [], "promises": []}
    ledger = promises.ledger(session, reminder.workspace_id)
    between = ledger.named_in(reminder.text)[:BRIEF_NOTES]
    return {
        "names": list(dict.fromkeys(ledger.names(p.owing) for p in between)),
        "promises": [ledger.as_json(p) for p in between],
    }


@router.get("/{reminder_id}/brief/contacts")
def reminder_contacts(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """The contacts it is with, for their page before you meet (`contact_brief`): named among its people, with an `@`,
    or in its words. A private contact is never one, nor anybody in a private space's reminder."""
    reminder = _existing(session, reminder_id)
    if _notice(session, reminder) is not None:
        return {"contacts": []}
    return {"contacts": people.contacts_in(session, reminder.text, reminder_detail.people_out(reminder.people))}


def _named_in(text: str, entities: list) -> list:
    """The entities a reminder's words name. A cheap substring test first: the name's rule is read only for
    names the words already hold, so thousands of entities cost one scan each."""
    words = text.casefold()
    return [
        entity
        for entity in entities
        if any(name.casefold() in words for name in people_names.names_of(entity))
        and people_names.Names(people_names.names_of(entity), person=entity.kind in (None, "person")).first(text)
    ]
