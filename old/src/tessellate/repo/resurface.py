"""The resurfacing score rows behind `api/routes_resurface.py`.

See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import NoteScore


def score_for_note(session: Session, entry_id: int) -> NoteScore | None:
    """The score row of this note (by `entry_id`, never the row's own id), or None."""
    return session.scalar(select(NoteScore).where(NoteScore.entry_id == entry_id))
