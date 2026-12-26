"""The contact book read by the year and by the file: birthdays (L-general-4686) and .vcf (L-general-4687).

A private contact is left out of both, as a private note is left out of the calendar and of an export."""

from __future__ import annotations

import json
from datetime import date

from sqlalchemy.orm import Session

from tessellate.core import birthday
from tessellate.entry import contact_people
from tessellate.entry import people_names as said
from tessellate.repo import contact_relations, contacts, other_names


def _open(session: Session):
    """Each contact whose words may leave its own page, with its details and fields."""
    hidden = contact_people.left_out(session)
    for contact, _entity in contacts.everyone(session):
        if hidden(contact) or contacts.row(contact)["locked"]:
            continue
        yield contact, other_names.plain_details(contact), contacts._json_list(contact.fields)


def birthdays(session: Session, start: date, end: date) -> list[dict]:
    """`{day, contact_id, name, age}` for each birthday falling in [start, end], soonest first."""
    found = [
        {"day": day.isoformat(), "contact_id": contact.id, "name": contact.name, "age": age}
        for contact, _details, fields in _open(session)
        for day, age in birthday.falls(birthday.of(contact.birthday, fields), start, end)
    ]
    return sorted(found, key=lambda row: (row["day"], row["name"].casefold()))


def cards(session: Session) -> list[dict]:
    """Every open contact as `core/vcard.write` takes it."""
    out = []
    for contact, details, fields in _open(session):
        born = birthday.of(contact.birthday, fields)
        kept = [f for f in fields if not (born and str(f["label"]).strip().casefold() in birthday.LABELS and birthday.parse(f["value"]) == born)]
        related = [(r["kind"], r["name"]) for r in contact_relations.listing(session, contact) if not contact.is_private]
        out.append({"related": related, "name": contact.name, "details": details, "fields": kept, "birthday": born, "description": contact.description or ""})
    return out


def _key(row: dict) -> str:
    value = str(row.get("value", ""))
    if row.get("kind") == "phone":
        digits = "".join(c for c in value if c.isdigit())
        return f"phone:{digits[-9:]}" if len(digits) >= 6 else ""
    return f"{row.get('kind')}:{value.casefold().strip()}"


def _additions(details: list, fields: list, born: str, description: str, card: dict) -> dict:
    """What `card` holds that this contact does not: nothing already kept is ever changed."""
    held = {_key(row) for row in details}
    labels = {(str(f["label"]).casefold(), str(f["value"]).casefold()) for f in fields}
    new_details = [row for row in card["details"] if _key(row) not in held]
    new_fields = [f for f in card["fields"] if (f["label"].casefold(), f["value"].casefold()) not in labels]
    out: dict = {}
    if new_details:
        out["details"] = (details + new_details)[: contacts.MAX_DETAILS]
    if new_fields:
        out["fields"] = (fields + new_fields)[: contacts.MAX_FIELDS]
    if card["birthday"] and not born:
        out["birthday"] = card["birthday"]
    if card["description"] and not description.strip():
        out["description"] = card["description"]
    return out


def _held(session: Session) -> tuple[dict[str, int], dict[str, int], dict[int, tuple], dict[int, str]]:
    """Who is already here: by name, by email or phone, what each holds, and the names."""
    by_name: dict[str, int] = {}
    by_key: dict[str, int] = {}
    held: dict[int, tuple] = {}
    names: dict[int, str] = {}
    for contact, _entity in contacts.everyone(session):
        by_name.setdefault(said.folded(contact.name), contact.id)
        names[contact.id] = contact.name
    for contact, details, fields in _open(session):
        held[contact.id] = (details, fields, birthday.of(contact.birthday, fields), contact.description or "")
        for row in details:
            if key := _key(row):
                by_key.setdefault(key, contact.id)
    return by_name, by_key, held, names


def preview(session: Session, found: list[dict]) -> list[dict]:
    """Each card beside the person it matches (the same name, email or phone), and what it would add to them.
    A private contact matches by name only, and is never added to."""
    by_name, by_key, held, names = _held(session)
    out = []
    seen: set[str] = set()
    for card in found:
        match = by_name.get(said.folded(card["name"])) or next((by_key[k] for k in map(_key, card["details"]) if k in by_key), None)
        adds = _additions(*held[match], card) if match in held else {}
        twice = match is None and said.folded(card["name"]) in seen
        seen.add(said.folded(card["name"]))
        status = "repeat" if twice else "new" if match is None else "more" if adds else "same"
        out.append({"card": card, "status": status, "contact_id": match, "name": names.get(match) if match else None, "adds": adds})
    _links(session, out, by_name)
    return out


def _links(session: Session, rows: list[dict], by_name: dict[str, int]) -> None:
    """Each row's `links`: the `(kind, folded name)` its card names that can be made and are not yet, each pair once
    (both cards of a pair say it). One with a link to add is "more" though its own words are here."""
    coming = {said.folded(row["card"]["name"]) for row in rows} | set(by_name)
    seen: set[frozenset] = set()
    for row in rows:
        mine = said.folded(row["card"]["name"])
        row["links"] = []
        for kind, name in row["card"].get("related", []):
            other = said.folded(name)
            pair = frozenset((mine, other))
            if row["status"] == "repeat" or kind not in contact_relations.KINDS or other == mine or other not in coming or pair in seen:
                continue
            if mine in by_name and other in by_name and contact_relations.between(session, by_name[mine], by_name[other]):
                continue
            seen.add(pair)
            row["links"].append((kind, other))
        if row["links"] and row["status"] == "same":
            row["status"] = "more"


def link_up(session: Session, rows: list[tuple[int, dict]]) -> list[dict]:
    """Make the links of the rows taken (`(the contact's id, its preview row)`): what Undo takes off. A private
    contact is left out, as it is of the file written."""
    by_name = _held(session)[0]
    by_name.update({said.folded(row["card"]["name"]): i for i, row in rows})
    made = []
    for contact_id, row in rows:
        for kind, other in row["links"]:
            one, two = contacts.find(session, contact_id), contacts.find(session, by_name.get(other, 0))
            if one is None or two is None or one.is_private or two.is_private or contact_relations.between(session, one.id, two.id):
                continue
            made.append({"contact": one.id, "relation": contact_relations.link(session, one, two, kind).id})
    return made


def before(session: Session, contact_id: int, changes: dict) -> dict:
    """What `changes` is about to replace, for the Undo."""
    contact = contacts.get(session, contact_id)
    held = {
        "details": other_names.plain_details(contact),
        "fields": json.loads(contact.fields or "[]"),
        "birthday": contact.birthday,
        "description": contact.description,
    }
    return {key: held[key] for key in changes}
