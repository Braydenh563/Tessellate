"""The meeting-prep brief of a reminder, out of routes_reminders.py for its size cap (L-general-11)."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from tessellate.ai import promises
from tessellate.ai.promises_read import names_somebody, who_key
from tessellate.api.routes_reminders import _existing, _notice
from tessellate.core.deps import get_session
from tessellate.entry import meeting_reminder, people_names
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

    words = meeting_reminder.about(session, reminder)
    named = _named_in(words, entities_repo.unmerged(session), promise_rows.people(session))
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
    words = meeting_reminder.about(session, reminder)
    known = frozenset(who_key(name) for name in promise_rows.people(session))
    if _notice(session, reminder) is not None or not names_somebody(words, known):
        return {"names": [], "promises": []}
    ledger = promises.ledger(session, reminder.workspace_id)
    between = ledger.named_in(words)[:BRIEF_NOTES]
    return {
        "names": list(dict.fromkeys(ledger.names(p.owing) for p in between)),
        "promises": [ledger.as_json(p) for p in between],
    }


def _alone(text: str, entities: list, people: list[str]) -> set[int]:
    """The people the words call by a first name nobody else has: "Call Priya", with one Priya in the notebook."""
    said = set(re.findall(r"[^\W_]+", text.casefold()))
    full: dict[str, set[str]] = {}
    for name in people:
        first, _, rest = people_names.folded(name).partition(" ")
        if rest and first in said and not people_names.is_ordinary(first):
            full.setdefault(first, set()).add(people_names.folded(name))
    only = {next(iter(names)) for names in full.values() if len(names) == 1}
    return {entity.id for entity in entities if people_names.folded(entity.name) in only} if only else set()


def _named_in(text: str, entities: list, people: list[str]) -> list:
    """The entities a reminder's words name. A cheap substring test first: the name's rule is read only for
    names the words already hold, so thousands of entities cost one scan each."""
    words = text.casefold()
    alone = _alone(text, entities, people)
    return [
        entity
        for entity in entities
        if entity.id in alone
        or any(name.casefold() in words for name in people_names.names_of(entity))
        and people_names.Names(people_names.names_of(entity), person=entity.kind in (None, "person")).first(text)
    ]
