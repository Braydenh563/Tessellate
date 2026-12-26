"""Who said it: where a mention, a person and each of their other names came from. The one place that knows.

1. A mention (`EntityMention.found_by`) is a model's (`MODEL`), a match by a name kept by hand (`NAME`) or an "@" (`AT`).
2. Only the last two are the app's own (`ours`): sealing, a re-link and an Undo take back those and never a model's,
   whatever the clock said. A model that reads the note and finds the same person makes the mention its own.
3. A person (`Entity.made_by`) keeps the contact that made them; none, and a model read them out of a note.
4. An other name (`Entity.names_from`, by its folded name) keeps the contact it was given through, and for one a
   rename brought, the name it was before (`was`), so renaming back takes it off again.
5. The three columns are nullable and are added at the next start; no row is rewritten. NULL is "not known": it is
   kept, never taken for the app's. One thing is known without it: a note no model has read holds no model's mention.
6. A person whose contacts are all sealed and whom no note names leaves the plain table: deleted when their contact
   provably made them, else the row stays and its name alone goes (`Entity.name` "", put back by the unsealing).
7. A contact that goes while another open one has its name hands its person on (`repo/other_names.hand_on`)."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import and_, or_

from tessellate.core.database import Entity, EntityMention, Entry
from tessellate.entry.people_names import folded

MODEL, NAME, AT = "model", "name", "at"
OURS = (NAME, AT)


def ours():  # noqa: ANN201
    """A condition on a mention joined to its note: the app made it."""
    return or_(EntityMention.found_by.in_(OURS), and_(EntityMention.found_by.is_(None), Entry.entities_extracted_at.is_(None)))


def is_ours(found_by: str | None, entry: Entry) -> bool:
    return found_by in OURS or (found_by is None and entry.entities_extracted_at is None)


def of(entity: Entity, name: str) -> dict:
    """`{"contact": id, "was": name}` of one name of theirs; empty when it is not known."""
    return (entity.names_from or {}).get(folded(name)) or {}


def put(entity: Entity, name: str, source: dict | None) -> None:
    """Keep where a name came from, or forget it."""
    held = {key: value for key, value in (entity.names_from or {}).items() if key != folded(name)}
    if source:
        held[folded(name)] = source
    entity.names_from = held or None


def given_through(entity: Entity, contact_ids: Iterable[int]) -> set[str]:
    """The names, folded, that came with one of these contacts."""
    ids = set(contact_ids)
    return {name for name, source in (entity.names_from or {}).items() if source.get("contact") in ids}


def merged(keep: Entity, gone: Entity) -> dict | None:
    """`keep`'s names with `gone`'s: each keeps the contact it came with, and `gone`'s own name is the contact's that made them."""
    own = {folded(gone.name): {"contact": gone.made_by}} if gone.made_by else {}
    return {**(gone.names_from or {}), **own, **(keep.names_from or {})} or None
