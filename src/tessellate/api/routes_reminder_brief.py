"""The meeting-prep brief of a reminder, out of routes_reminders.py for its size cap (L-general-11)."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from tessellate.ai import promises, reminder_detail
from tessellate.ai.promises_read import names_somebody, who_key
from tessellate.api.routes_reminders import _existing, _notice
from tessellate.core.deps import get_session
from tessellate.entry import meeting_reminder, people, people_names
from tessellate.entry.manager_text import extract_title, plain_label, readable_content
from tessellate.entry.properties import strip as strip_properties
from tessellate.repo import promises as promise_rows
from tessellate.repo import reminders as reminder_repo

router = APIRouter(prefix="/reminders", tags=["reminders"])

#: How many notes a brief lists: a glance before a meeting, not a search.
BRIEF_NOTES = 5
#: How many open reminders, soonest first, the list is told about: the ones a person reads down to.
BRIEFED = 200


@router.get("/briefs")
def reminder_briefs(session: Session = Depends(get_session)) -> dict[int, dict]:
    """`{reminder id: {names, notes}}`: who each open reminder names and how many notes name them, for the Reminders
    list to offer before the reminder is due. The same rules as `reminder_brief`; one with no notes is left out."""
    from tessellate.repo import entities as entities_repo

    rows, _ = reminder_repo.page(session, limit=BRIEFED, offset=0, include_done=False)
    rows = [r for r in rows if _notice(session, r) is None]
    #: Everybody any of them names, found in one reading of all the words, before each is read by itself.
    anywhere = _holding("\n".join(r.text for r in rows).casefold(), entities_repo.sayable(session)) if rows else []
    named = {r.id: _named_in(r.text, anywhere) for r in rows} if anywhere else {}
    naming = entities_repo.notes_naming_each(session, {e.id for found in named.values() for e in found})
    counted = {r.id: _counted(r, named.get(r.id, []), naming) for r in rows}
    return {i: brief for i, brief in counted.items() if brief["notes"]}


def _counted(reminder, named: list, naming: dict[int, dict[int, str]]) -> dict:  # noqa: ANN001
    """Who a reminder names and how many notes of its own space name them, less the note it is about."""
    notes: set[int] = set()
    names = []
    for entity in named:
        here = {n for n, space in naming.get(entity.id, {}).items() if space == reminder.workspace_id and n != reminder.entry_id}
        if here:
            names.append(entity.name)
            notes |= here
    return {"names": names, "notes": len(notes)}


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
    named = _named_in(words, entities_repo.sayable(session))
    found = entities_repo.newest_notes_naming(
        session, [e.id for e in named], reminder.workspace_id, reminder.entry_id, BRIEF_NOTES
    )
    out = []
    for entry, _ in found:
        text = strip_properties(readable_content(entry))
        out.append({"id": entry.id, "title": _title(text), "updated_at": entry.updated_at.isoformat()})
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


@router.get("/{reminder_id}/brief/contacts")
def reminder_contacts(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """The contacts it is with, for their page before you meet (`contact_brief`): named among its people, with an `@`,
    or in its words. A private contact is never one, nor anybody in a private space's reminder."""
    #: A row still on screen may be of a reminder since deleted: nobody to meet, not a 404 in the console.
    reminder = reminder_repo.find(session, reminder_id)
    if reminder is None or _notice(session, reminder) is not None:
        return {"contacts": []}
    called = [*reminder_detail.people_out(reminder.people), *meeting_reminder.coming(session, reminder)]
    return {"contacts": people.contacts_in(session, reminder.text, called)}


def _alone(text: str, entities: list) -> set[int]:
    """The people the words call by a first name nobody else has: "Call Priya", with one Priya in the notebook. Counted
    among `entities` alone, the people a brief may name: a second Priya who is private must not change the answer."""
    said = set(re.findall(r"[^\W_]+", text.casefold()))
    full: dict[str, set[str]] = {}
    for name in (name for e in entities if e.kind in (None, "person") for name in people_names.names_of(e)):
        first, _, rest = people_names.folded(name).partition(" ")
        if rest and first in said and not people_names.is_ordinary(first):
            full.setdefault(first, set()).add(people_names.folded(name))
    only = {next(iter(names)) for names in full.values() if len(names) == 1}
    return {entity.id for entity in entities if people_names.folded(entity.name) in only} if only else set()


def _title(text: str) -> str:
    """The note's title; one cut out of a longer sentence says so."""
    title = extract_title(text) or plain_label(text, 60)
    said = plain_label(text, 400)
    return f"{title}…" if said.startswith(title) and said[len(title):len(title) + 1] == " " and "\n" not in text.strip()[: len(title) + 1] else title


def _holding(words: str, entities: list) -> list:
    return [e for e in entities if any(name.casefold() in words for name in people_names.names_of(e))]


def _named_in(text: str, entities: list) -> list:
    """The entities a reminder's words name. A cheap substring test first: the name's rule is read only for
    names the words already hold, so thousands of entities cost one scan each."""
    alone = _alone(text, entities)
    held = {entity.id for entity in _holding(text.casefold(), entities)}
    return [
        entity
        for entity in entities
        if entity.id in alone
        or entity.id in held
        and people_names.Names(people_names.names_of(entity), person=entity.kind in (None, "person")).first(text)
    ]
