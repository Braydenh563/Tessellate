"""Contacts as `sync_rows` carries them (L-general-3191): the name and the other names, the details, the fields, the
birthday, and the log with its notes. A private contact stays home, and one made private is taken back."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import Contact, ContactInteraction, ContactNote, ContactRelation
from tessellate.entry import sync_named
from tessellate.entry.sync_facts import iso, when
from tessellate.entry.sync_rows import Kind
from tessellate.repo import contact_relations, contacts, other_names


def _items(stored: str | None) -> list:
    found = json.loads(stored or "[]")
    return found if isinstance(found, list) else []


def _said(line: dict) -> set[str]:
    """The words of a contact, each apart."""
    rows = [*(line.get("details") or []), *(line.get("fields") or [])]
    return {str(w).strip() for w in (line.get("name"), line.get("description"), *(r.get("value") for r in rows if isinstance(r, dict)),
                                     *(x.get("text") for x in line.get("log") or [] if isinstance(x, dict))) if w}


class Contacts(Kind):
    name = "contact"
    said = "contact"
    model = Contact
    #: One in the bin travels as binned; the log tells of one deleted for good.
    binned = False
    owns = ()
    #: Its links to other contacts (`repo/contact_relations.py`), as `kind|sid` on both ends. A key of their own: an
    #: older version reads "on" for saved links alone, and would drop what those are put on.
    attaches = True
    told_under, kept_under = "links", "attached_contact"

    def changed(self, row: Contact) -> Any:
        return row.updated_at

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        return {i: None for i in session.scalars(select(Contact.id).where(Contact.is_private.is_(True)))}

    def record(self, row: Contact) -> dict[str, Any]:
        return {"name": row.name, "description": row.description or "", "details": other_names.plain_details(row),
                "fields": _items(row.fields), "birthday": row.birthday or "",
                "deleted_at": iso(row.deleted_at)}

    def _log(self, session: Session, contact_id: int) -> tuple[list[ContactInteraction], dict[int, list[int]]]:
        """(its log, the notes on each line)."""
        log = list(session.scalars(select(ContactInteraction).where(ContactInteraction.contact_id == contact_id)
                                   .order_by(ContactInteraction.at, ContactInteraction.id)))
        notes: dict[int, list[int]] = defaultdict(list)
        for on, entry_id in session.execute(select(ContactNote.interaction_id, ContactNote.entry_id)
                                            .where(ContactNote.interaction_id.in_([x.id for x in log])).order_by(ContactNote.id)):
            notes[on].append(entry_id)
        return log, notes

    def whole(self, session: Session, names: Any, row: Contact) -> dict[str, Any]:
        log, notes = self._log(session, row.id)
        return {**self.record(row), "also": sorted(other_names.of_contact(session, row)),
                "log": [{"at": iso(x.at), "text": x.text, "notes": sorted(sync_named.sids(session, names, "note", notes[x.id]))} for x in log]}

    def values(self, line: dict) -> dict[str, Any]:
        return {"name": contacts._clean_name(line.get("name")), "description": str(line.get("description") or "").strip()[:20_000],
                "details": json.dumps(contacts.clean_details(line.get("details"))), "fields": json.dumps(contacts.clean_fields(line.get("fields"))),
                "birthday": contacts._birthday(line.get("birthday")), "deleted_at": clock.naive_utc(when(line.get("deleted_at")))}

    def attached(self, session: Session, names: Any) -> dict[int, list[str]]:
        out: dict[int, list[str]] = defaultdict(list)
        for row in session.scalars(select(ContactRelation).order_by(ContactRelation.id)):
            for end in (row.contact_id, row.other_id):
                other, kind = contact_relations.read_from(row, end)
                if sid := sync_named.sid(session, names, "contact", other):
                    out[end].append(f"{kind}|{sid}")
        return out

    def speaks_of(self, on: str, listed: dict) -> bool:
        #: One made private there is not held there, and its links went with it: that is not an unlinking.
        return on.partition("|")[2] in listed

    def attach(self, session: Session, names: Any, row_id: int, on: str, put: bool) -> bool:
        kind, _, sid = on.partition("|")
        other = sync_named.local(session, names, "contact", sid)
        if other is None or other == row_id or kind not in contact_relations.KINDS:
            return False
        have = contact_relations.between(session, row_id, other)
        same = have is not None and contact_relations.read_from(have, row_id)[1] == kind
        if not put:
            if same:
                contact_relations.unlink(session, session.get(Contact, row_id), have.id)
            return True
        if have is None:  # one linked another way here keeps that
            contact_relations.link(session, session.get(Contact, row_id), session.get(Contact, other), kind)
            return True
        return same

    def arrive(self, session: Session, names: Any, row: Contact, line: dict) -> None:
        if names.local(self.name, str(line.get("sid") or "")) is None:  # new here: its person is found or made, as for a new contact
            contacts.link_by_name(session, row)
        known = {name.casefold() for name in (row.name, *other_names.of_contact(session, row))}
        for name in line.get("also") or []:  # joined, never taken off: a name here may be the notes' own
            if isinstance(name, str) and name.casefold() not in known:
                try:
                    other_names.add(session, name, contact=row, anyway=True)
                except (contacts.Invalid, contacts.Conflict):
                    continue  # no name, or somebody else's here
        self._write_log(session, names, row, line.get("log"))

    def _write_log(self, session: Session, names: Any, row: Contact, lines: object) -> None:
        log, notes = self._log(session, row.id)
        here = {(iso(x.at), x.text): x for x in log}
        for x in lines if isinstance(lines, list) else []:
            at, text = when(x.get("at")) if isinstance(x, dict) else None, str(x.get("text") or "").strip()[:10_000] if isinstance(x, dict) else ""
            if at is None or not text:
                continue
            item = here.pop((iso(at), text), None)
            if item is None:
                item = ContactInteraction(contact_id=row.id, at=clock.naive_utc(at), text=text)
                session.add(item)
                session.flush()
            on = sync_named.locals_(session, names, "note", x.get("notes"), contacts.MAX_NOTES_PER_INTERACTION)
            contacts._set_notes(session, item, list(dict.fromkeys([*on, *sync_named.untold(session, names, "note", notes[item.id])])))
        for gone in here.values():
            session.execute(delete(ContactNote).where(ContactNote.interaction_id == gone.id))
            session.delete(gone)

    def spare(self, names: Any, mine: dict, theirs: dict) -> dict[str, Any] | None:
        """A second contact, when this one says something the later one does not."""
        return dict(mine) if _said(mine) - _said(theirs) else None

    def words(self, row: Contact) -> str:
        return ""  # the log names a contact by its number alone: it may be made private later

    def remove(self, session: Session, names: Any, row: Contact, private: bool) -> bool:
        contacts.remove(session, row, unmade=True)
        return True

    def end(self, session: Session, names: Any, row: Contact) -> bool:
        """To the bin here; one already there goes for good, as it did on the other computer."""
        if row.deleted_at is None:
            contacts.delete(session, row)
        else:
            contacts.purge(session, row)
        return True
