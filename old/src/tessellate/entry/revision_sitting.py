"""History rows per sitting, not per save (L-general-2067).

30 saves in 3 s made 31 revisions, so a night's autosaves pushed every real version out of the 20 kept. A save within
`SECONDS` of the newest revision adds no row: that row already holds the version from before the sitting.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Entry, EntryRevision, utcnow
from tessellate.entry import manager

SECONDS = 120


def record(session: Session, entry: Entry):  # noqa: ANN201
    """`manager.record_revision`, unless this save belongs to the sitting the newest revision already covers."""
    latest = session.scalars(
        select(EntryRevision).where(EntryRevision.entry_id == entry.id).order_by(EntryRevision.id.desc()).limit(1)
    ).first()
    if latest is not None and latest.created_at is not None and SECONDS:
        if (utcnow().replace(tzinfo=None) - latest.created_at.replace(tzinfo=None)).total_seconds() < SECONDS:
            latest.created_at = utcnow()  # the sitting goes on from this save
            return latest
    return manager.record_revision(session, entry)
