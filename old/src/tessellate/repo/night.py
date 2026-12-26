"""The overnight runs' rows behind `api/routes_night.py`.

See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core.database import NightRun


def run_exists(session: Session, run_id: int) -> bool:
    """Whether a night run with this id is on record."""
    return session.get(NightRun, run_id) is not None
