"""A private note's tags inside an event payload (L-general-779).

The audit log keeps a note's whole state as before/after payloads. A private
note's text is already ciphertext there; its `tags` list is sealed the same way
(`sealed_in`, called by `events._private_words`), so no tag of a private note
sits in the clear in `audit_log.payload`. `tags_in` reads either form: a plain
list (an ordinary note, or a row older than this) or a sealed one. With the
vault locked a sealed list reads as None, so a restore leaves the note's tags
alone instead of writing none (`stored`).
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from tessellate.core import crypto, vault


def _private_entry(session: Session, entity_id: int | None) -> bool:
    from tessellate.core.database import Entry

    with session.no_autoflush:
        row = session.get(Entry, entity_id) if entity_id is not None else None
    return bool(row is not None and row.is_private)


def sealed_in(session: Session, entity_type: str, entity_id: int | None, payload: Any) -> Any:
    """`payload` with a private note's tag lists sealed. With no key they are
    left out, so a replay keeps the note's tags as they are rather than writing none."""
    if entity_type != "entry" or not isinstance(payload, dict) or not _private_entry(session, entity_id):
        return payload
    key = vault.key()
    fresh = {}
    for side in ("before", "after"):
        state = payload.get(side)
        if isinstance(state, dict) and isinstance(state.get("tags"), list):
            rest = {k: v for k, v in state.items() if k != "tags"}
            fresh[side] = rest if key is None else {**rest, "tags": crypto.encrypt(key, json.dumps(state["tags"]))}
    return {**payload, **fresh}


def tags_in(value: Any) -> list[str] | None:
    """The tag list a payload holds, plain or sealed. None for a sealed list
    this key does not open (the vault is locked, or the key was rotated)."""
    if isinstance(value, str) and crypto.is_encrypted(value):
        key = vault.key()
        if key is None:
            return None
        try:
            value = json.loads(crypto.decrypt(key, value))
        except (crypto.DecryptionError, ValueError):
            return None
    return [str(tag) for tag in value] if isinstance(value, list) else []


def stored(value: Any, current: str) -> str:
    """The JSON text to store for a payload's tags: `current` when they cannot be opened."""
    tags = tags_in(value)
    return current if tags is None else json.dumps(tags)
