"""The filing offer as a note keeps it: read whole, and scrubbed when a note turns private.

Apart from `filing_offer`, which writes titles with a model: sealing a note must not depend on that."""

from __future__ import annotations

import json

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from tessellate.core.database import Entry

#: A title longer than this is cut at a word.
TITLE_MAX = 60


def _empty() -> dict:
    return {"title": "", "links": [], "dropped": [], "title_dropped": False}


def read(entry) -> dict:  # noqa: ANN001
    """The kept record, whatever the column holds."""
    try:
        value = json.loads(getattr(entry, "filing_offer", "") or "{}")
    except (TypeError, ValueError):
        value = {}
    out = _empty()
    if isinstance(value, dict):
        out["title"] = str(value.get("title") or "")[:TITLE_MAX]
        out["links"] = [link for link in value.get("links") or [] if isinstance(link, dict) and isinstance(link.get("id"), int)]
        out["dropped"] = [i for i in value.get("dropped") or [] if isinstance(i, int)]
        out["title_dropped"] = bool(value.get("title_dropped"))
    return out


def scrub(session: Session, entry_id: int) -> None:
    """A note turned private: its own offer goes (a title drawn from its text), and no other note's offer keeps
    a link to it, whose `name` is its first line (audit 2026-12-21, B1)."""
    session.execute(update(Entry).where(Entry.id == entry_id).values(filing_offer=""))
    needle = f'"id": {entry_id}'
    for row in session.scalars(select(Entry).where(Entry.id != entry_id, Entry.filing_offer.contains(needle))):
        kept = read(row)
        value = json.loads(row.filing_offer)
        value["links"] = [link for link in kept["links"] if link["id"] != entry_id]
        value["dropped"] = [i for i in kept["dropped"] if i != entry_id]
        row.filing_offer = json.dumps(value)
