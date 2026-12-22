"""What a contact's page says beside its own record: the promises open with them, and who they are named with.

Both are read from the notes as they stand by the pages that own them (Notes, Promises; the person's own page), so the
contact says the same thing they do. A locked contact says neither.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai import promises
from tessellate.ai.promises_read import MINE, THEIRS, who_key
from tessellate.api import routes_entities
from tessellate.repo import entities as entities_repo

#: Rows of each on the page; the pages they come from list them all.
MOST_PROMISES = 12
MOST_NAMED_WITH = 12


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


def between(session: Session, page: dict) -> dict:
    """`page` with `promises` and `named_with`."""
    if page["locked"]:
        return {**page, "promises": [], "named_with": []}
    names = [page["name"], page.get("entity_name") or "", *page["also_called"]]
    return {**page, "promises": _promises(session, names), "named_with": _named_with(session, page["entity_id"])}
