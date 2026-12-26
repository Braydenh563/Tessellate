"""The private notes a private meeting's last time is looked for among (`api/meeting_before.py`).
Read only; see `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry

#: Far more than a weekly meeting fills in two years.
MAX_LOOKED_AT = 200


def private_notes(session: Session) -> list[Entry]:
    """Newest first, none binned or a draft. Their tags are sealed, so the caller asks the text whether it is a meeting."""
    shown = [Entry.is_deleted == False, Entry.is_draft == False, Entry.is_board == False, Entry.is_private == True]  # noqa: E712
    return list(session.scalars(select(Entry).where(*shown).order_by(Entry.created_at.desc(), Entry.id.desc()).limit(MAX_LOOKED_AT)))
