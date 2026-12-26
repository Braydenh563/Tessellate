"""The meetings an earlier one is looked for among (the meeting page's "Last time").
Read only; see `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Entry
from tessellate.entry import meetings as shape

#: Far more than a weekly meeting fills in two years.
MAX_LOOKED_AT = 200


def recent(session: Session, *, private: bool) -> list[Entry]:
    """Newest first: none binned or a draft, and private ones only for a private one. A private note's tags are sealed,
    so its caller asks the text whether it is a meeting."""
    shown = [Entry.is_deleted == False, Entry.is_draft == False, Entry.is_board == False]  # noqa: E712
    tagged = Entry.tags.like(f'%"{shape.MEETING_TAG}"%', escape=LIKE_ESCAPE)
    query = select(Entry).where(*shown, Entry.is_private == private, *(() if private else (tagged,))).order_by(Entry.created_at.desc(), Entry.id.desc())
    return list(session.scalars(query.limit(MAX_LOOKED_AT)))
