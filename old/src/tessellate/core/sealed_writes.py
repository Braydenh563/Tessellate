"""Writes that go round the session: a Core UPDATE never reaches the flush that seals private words."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core.database import _SEALED_COLUMNS, _sealed_owner_private
from tessellate.core.database_base import seal_mark


def seal_values(session: Session, obj: object, values: dict) -> dict:
    """What a Core UPDATE of `obj` writes, its sealed columns marked when `obj` is
    sealed: such a write never reaches `_seal_private_writes` (L-general-3833)."""
    columns = _SEALED_COLUMNS.get(type(obj), ())
    if not any(name in columns for name in values) or not _sealed_owner_private(session, obj):
        return values
    return {name: (seal_mark(value) or value) if name in columns else value for name, value in values.items()}
