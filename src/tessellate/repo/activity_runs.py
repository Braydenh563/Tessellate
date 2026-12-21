"""The kept Agent runs of the Activity panel (L-chat-1113): the queries behind `api/routes_activity_runs.py`."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from tessellate.core.database import ActivityRun


def newest(session: Session, limit: int) -> Sequence[ActivityRun]:
    """The `limit` runs that ended last, newest first."""
    return session.scalars(select(ActivityRun).order_by(ActivityRun.ended.desc()).limit(limit)).all()


def keep(session: Session, run: ActivityRun, rows: int) -> None:
    """Store one run, then prune to the newest `rows` (flushes; the route commits)."""
    session.merge(run)
    session.flush()
    kept = select(ActivityRun.run_id).order_by(ActivityRun.ended.desc()).limit(rows)
    session.execute(delete(ActivityRun).where(ActivityRun.run_id.not_in(kept)))


def remove(session: Session, run_id: str) -> None:
    session.execute(delete(ActivityRun).where(ActivityRun.run_id == run_id))
