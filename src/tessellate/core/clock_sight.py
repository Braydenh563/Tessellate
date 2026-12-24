"""Whether to believe the clock before something is dropped for its age.

A computer with a flat clock battery starts years out until the network puts it
right. The bin and a note's older versions are cleared by age at the start, so
one such start dropped both for good. Anything cleared by age waits until the
notebook has been used on a day close to this one: a wrong clock is put right
by then, and someone back from a long time away keeps their bin a day longer.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import AuditLog, utcnow

#: The last use before today's has to be this near. A jump shorter than this clears what was due within it anyway.
NEAR = timedelta(days=14)
#: Today's own use does not count: it is on the same clock.
TODAY = timedelta(hours=12)


def believable(session: Session) -> bool:
    """False when the last recorded act before today is far behind.
    A notebook with nothing recorded before today has no past to compare with, and is believed."""
    now = utcnow().replace(tzinfo=None)
    before = session.scalars(
        select(AuditLog.created_at)
        .where(AuditLog.created_at < now - TODAY)
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    ).first()
    if before is None or now - before.replace(tzinfo=None) <= NEAR:
        return True
    logging.getLogger("tessellate.startup").info(
        "nothing is cleared by age today: the notebook was last used on %s, so the clock may be wrong", before.date()
    )
    return False
