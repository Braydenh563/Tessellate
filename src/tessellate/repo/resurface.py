"""The resurfacing score rows behind `api/routes_resurface.py`.

See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core.database import NoteScore


def score_by_id(session: Session, row_id: int) -> NoteScore | None:
    """The score row with this primary key, or None.

    The route passes a note's id here, which is the row's `id`, not its
    `entry_id`; the two agree only while the table is filled in note order
    (L-world-class row left for the owner, not changed by this move).
    """
    return session.get(NoteScore, row_id)
