"""What a contact's page says beside its own record: the promises open with them, and who they are named with.

Both are read from the notes as they stand by the pages that own them (Notes, Promises; the person's own page), so the
contact says the same thing they do. What it has in common with other contacts is read from their details. A locked
contact says none of it.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import promises
from tessellate.ai.promises_read import MINE, THEIRS, who_key
from tessellate.api import routes_entities
from tessellate.repo import contacts
from tessellate.repo import entities as entities_repo

#: Rows of each on the page; the pages they come from list them all.
MOST_PROMISES = 12
MOST_NAMED_WITH = 12
MOST_IN_COMMON = 8
#: A longer value is a remark about one person, not something two share.
MOST_SHARED_CHARS = 80
#: Fields that are one person's own, and mail anybody can have.
_OWN = re.compile(r"birth|born|bday|nick|pronoun|note|phone|mobile|email|passw|\bid\b", re.IGNORECASE)
_PUBLIC = re.compile(
    r"(?:gmail|googlemail|outlook|hotmail|live|msn|yahoo|ymail|icloud|me|mac|aol|proton|protonmail|pm|gmx|zoho|fastmail|mail|yandex|qq|163|126)"
    r"\.[a-z.]{2,8}$"
)


def _promises(session: Session, names: list[str]) -> list[dict]:
    book = promises.ledger(session)
    keys = {who_key(name) for name in names if name}
    open_now = [
        promise
        for state in ("open", "quiet")
        for side in (MINE, THEIRS)
        for promise in book.of(state, side)
        if keys & {key for owing in promise.owing for key in (owing, who_key(book.name(owing)))}
    ]
    rows = [(promise, book.as_json(promise)) for promise in open_now[:MOST_PROMISES]]
    return [
        {**{key: row[key] for key in ("id", "side", "what", "state", "due", "overdue", "guess")}, **row["said"][-1]}
        for _promise, row in rows
    ]


def _named_with(session: Session, entity_id: int | None) -> list[dict]:
    if entity_id is None or (entity := entities_repo.find(session, entity_id)) is None:
        return []
    visible = entities_repo.visible_note_ids(session)
    notes = [i for i in entities_repo.note_ids_naming(session, entity.id) if i in visible]
    return routes_entities.related_rows(session, entity, notes)[:MOST_NAMED_WITH] if notes else []


def _shares(details: list[dict], fields: list[dict]) -> dict[tuple[str, str], tuple[str, str]]:
    """What a contact can have in common with another, by `(kind, folded value)`: the label and value to show.
    A field by its own name (Company, School, Team), an address, and an email's domain where it is not a public one."""
    out: dict[tuple[str, str], tuple[str, str]] = {}
    for field in fields:
        label, value = field["label"].strip(), " ".join(field["value"].split())
        if label and 1 < len(value) <= MOST_SHARED_CHARS and not _OWN.search(label):
            out.setdefault((label.casefold(), value.casefold()), (label, value))
    for detail in details:
        value = " ".join(detail["value"].split())
        if detail["kind"] == "address" and value:
            out.setdefault(("address", value.casefold()), ("Address", value))
        elif detail["kind"] == "email" and (domain := value.rpartition("@")[2].casefold()) and not _PUBLIC.match(domain):
            out.setdefault(("email", domain), ("Email at", domain))
    return out


def _in_common(session: Session, page: dict) -> list[dict]:
    """The other contacts who share a field, an address or a workplace's email with this one, the smallest group first.
    A private contact is in nobody's list, and its own page is not compared: what it shares would name it."""
    mine = {} if page["is_private"] else _shares(page["details"], page["fields"])
    if not mine:
        return []
    who: dict[tuple[str, str], list[dict]] = {}
    for other, _entity in contacts.everyone(session):
        if other.id == page["id"] or other.is_private:
            continue
        for key in mine.keys() & _shares(*contacts.kept_lists(other)).keys():
            who.setdefault(key, []).append({"id": other.id, "name": other.name})
    rows = [{"label": mine[key][0], "value": mine[key][1], "contacts": people[:MOST_NAMED_WITH], "total": len(people)} for key, people in who.items()]
    return sorted(rows, key=lambda row: (row["total"], row["label"].casefold()))[:MOST_IN_COMMON]


def between(session: Session, page: dict) -> dict:
    """`page` with `promises`, `named_with` and `in_common`."""
    if page["locked"]:
        return {**page, "promises": [], "named_with": [], "in_common": []}
    names = [page["name"], page.get("entity_name") or "", *page["also_called"]]
    return {**page, "promises": _promises(session, names), "named_with": _named_with(session, page["entity_id"]), "in_common": _in_common(session, page)}
