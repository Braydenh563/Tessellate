"""`list_entities`: the Atlas people, places, projects and organisations, most mentioned first (L-chat-1652).

Reads only. An entity is a name the notebook found across notes (`Entity`, kind from `ENTITY_KINDS`); a merged
one has moved its mentions on and is left out. The count is notes, not mentions, so a name said twice in one
note counts once.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.core.database import ENTITY_KINDS, Entity, EntityMention, Entry

_LIMIT = 50


def _list_entities(session: Session, args: dict) -> dict:
    kind = str(args.get("kind") or "").strip().lower()
    if kind and kind not in ENTITY_KINDS:
        raise ToolError(f"Kind is one of {', '.join(ENTITY_KINDS)}.")
    notes = func.count(func.distinct(EntityMention.entry_id))
    query = (
        select(Entity.id, Entity.name, Entity.kind, Entity.aliases, notes.label("notes"))
        .join(EntityMention, EntityMention.entity_id == Entity.id)
        .join(Entry, Entry.id == EntityMention.entry_id)
        .where(Entity.merged_into.is_(None), Entry.deleted_at.is_(None), Entry.is_private.is_(False))
        .group_by(Entity.id)
        .order_by(notes.desc(), func.lower(Entity.name))
    )
    if kind:
        query = query.where(Entity.kind == kind)
    rows = session.execute(query.limit(_LIMIT)).all()
    return {
        "entities": [{"entity_id": r.id, "name": r.name, "kind": r.kind, "notes": r.notes, "also_called": r.aliases or []} for r in rows],
        "kind": kind or None,
        "label": f"Listed {len(rows)} {kind or 'name'}{'' if len(rows) == 1 else 's'} the notebook knows",
    }


ENTITY_SPECS = [
    ToolSpec(
        "list_entities",
        "The people, places, projects and organisations your notes mention. Most mentioned first; kind narrows it.",
        {"type": "object", "properties": {"kind": {"type": "string", "enum": list(ENTITY_KINDS)}}, "required": []},
        _list_entities,
    ),
]
