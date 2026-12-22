"""Which rows a session reads, as one value: the first part of the key of every answer kept from a session's rows."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Space

#: What `database._add_workspace_filter` narrows a read by.
_SCOPED_BY = ("workspace_id", "hidden_workspaces", "sealed_workspaces")


def scope(session: Session) -> tuple:
    """Which rows this session reads: the notebook, the space, and the spaces left out of it. It leads the key of every
    answer kept in memory from a session's rows: without it one space read another's counts and notes, and a private
    space shut since was still answered from. No space named reads as every space does."""
    space, hidden, sealed = (session.info.get(key) for key in _SCOPED_BY)
    return (str(session.get_bind().url), space or "all", tuple(sorted(hidden or ())), tuple(sorted(sealed or ())))


def rescope(session: Session, scoped: tuple) -> None:
    """Read as the session `scoped` (a `scope`) came from did: for a worker that builds what a request asked for."""
    session.info.update(zip(_SCOPED_BY, (scoped[1], list(scoped[2]), list(scoped[3])), strict=True))


def every_open_space(session: Session) -> tuple:
    """The `scope` of "All spaces" before any private space is opened: what the page asks for first after an unlock."""
    rows = session.execute(select(Space.id, Space.hidden_from_all, Space.is_private)).all()
    return (
        str(session.get_bind().url), "all",
        tuple(sorted(i for i, hidden, _private in rows if hidden)), tuple(sorted(i for i, _hidden, private in rows if private)),
    )
