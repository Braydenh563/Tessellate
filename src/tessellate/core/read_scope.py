"""Which rows a session reads, as one value: the first part of the key of every answer kept from a session's rows."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Space

_T = TypeVar("_T")

#: What `database._add_workspace_filter` narrows a read by.
_SCOPED_BY = ("workspace_id", "hidden_workspaces", "sealed_workspaces")


def scope(session: Session) -> tuple:
    """Which rows this session reads: the notebook, the space, and the spaces left out of it. It leads the key of every
    answer kept in memory from a session's rows: without it one space read another's counts and notes, and a private
    space shut since was still answered from. No space named reads as every space does."""
    space, hidden, sealed = (session.info.get(key) for key in _SCOPED_BY)
    return (str(session.get_bind().url), space or "all", tuple(sorted(hidden or ())), tuple(sorted(sealed or ())))


def nowhere(session: Session, where) -> bool:  # noqa: ANN001  (one table's condition)
    """True when a row this session did not find is not in a shut private space either. False with none shut: not asked."""
    if not session.info.get("sealed_workspaces"):
        return False
    #: The connection's own: the space filter reads the ORM's statements only.
    return session.connection().execute(select(1).where(where).limit(1)).first() is None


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


def once(session: Session, name: str, version: object, build: Callable[[], _T]) -> _T:
    """`build()`, read once by this session while `version` (the write counts it hangs on) and what the session may read
    stand: for a reading a page or a chat turn asks for many times over. With changes not yet written it is read anew."""
    if session.new or session.dirty or session.deleted:
        return build()
    key = (version, scope(session))
    held = session.info.get(name)
    if held is None or held[0] != key:
        held = session.info[name] = (key, build())
    return held[1]
