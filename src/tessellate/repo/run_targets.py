"""The things a run worked on (`JobRunLog.about`), read by kind for the Activity panel's names."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Conversation, Entry
from tessellate.core.database_models_more import Document, MediaUpload

_MODELS = {"note": Entry, "board": Entry, "document": Document, "chat": Conversation, "file": MediaUpload}


def by_kind(session: Session, kind: str, ids: Iterable) -> list:
    """Every target of `kind` among `ids` that is still there and in this space."""
    model = _MODELS.get(kind)
    return list(session.scalars(select(model).where(model.id.in_(ids)))) if model else []
