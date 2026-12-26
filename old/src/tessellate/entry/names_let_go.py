"""A name read out of notes goes when nothing uses it any more (L-general-3000).

The entity table is not sealed and nothing lists a name no note says, so one left behind by a note made private, or
deleted for good, was only readable in the file. It stays while a note, a contact in any space, another name merged
into it or the person's own work on it (a name, a kind, a merge: each is a row in the log) still uses it."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, aliased

from tessellate.core import database
from tessellate.core.database import Contact, Entity, EntityMention
from tessellate.core.database_models_more import AuditLog

#: The log's row for a name or a kind set by hand; it says neither.
EDITED = "entity_edited"
_CHUNK = 500


def named_in(session: Session, entry_ids: Iterable[int]) -> set[int]:
    """The names these notes say, to be asked for before their mentions go."""
    return set(session.scalars(select(EntityMention.entity_id).where(EntityMention.entry_id.in_(list(entry_ids)))))


def let_go(session: Session, entity_ids: Iterable[int] | None = None) -> int:
    """Delete those of `entity_ids` (every name, when None) that nothing uses. The caller commits."""
    session.flush()
    folded = aliased(Entity)
    unused = select(Entity).where(
        Entity.merged_into.is_(None),
        ~select(EntityMention.id).where(EntityMention.entity_id == Entity.id).exists(),
        ~select(folded.id).where(folded.merged_into == Entity.id).exists(),
        ~select(AuditLog.id).where(AuditLog.entity_type == "entity", AuditLog.entity_id == Entity.id).exists(),
    )
    with database.impersonate_workspace(session, ""):  # a contact in any space
        kept = set(session.scalars(select(Contact.entity_id).where(Contact.entity_id.is_not(None))))
        if entity_ids is None:
            rows = list(session.scalars(unused))
        else:
            ids = sorted(entity_ids)
            rows = [row for at in range(0, len(ids), _CHUNK) for row in session.scalars(unused.where(Entity.id.in_(ids[at : at + _CHUNK])))]
        gone = [row.id for row in rows if row.id not in kept and not row.aliases]
        for at in range(0, len(gone), _CHUNK):
            session.execute(delete(Entity).where(Entity.id.in_(gone[at : at + _CHUNK])).execution_options(synchronize_session="fetch"))
    return len(gone)
