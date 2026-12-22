"""What a session answering for the AI may read: no private document, but in a chat opened inside its own open space.

A private note is refused by each reader (`Entry.is_private` in its query). Documents came later and most readers
did not ask: they were kept out only by their space being private. A space turned ordinary with "Keep it private"
leaves its documents sealed in an ordinary space, and there one attached to a chat, open behind "Summarise this",
named by its title or listed by a tool went to the model in full (audit 1222). One rule on the session, as the bin
has (`database._hide_binned`), so a reader written tomorrow cannot forget it.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import event, or_
from sqlalchemy.orm import Session, with_loader_criteria

from tessellate.core import private_turn, vault
from tessellate.core.database import Document

#: `session.info` key: this session answers a chat turn or a tool call.
FOR_AI = "reads_for_ai"


def own_space(session: Session) -> str:
    """The private space this chat was opened inside, while it is open, else "": its own rows are what that chat reads (INBOX 1727)."""
    return (session.info.get("workspace_id") or "") if session.info.get(private_turn.IN_PRIVATE_SPACE) and vault.key() is not None else ""


def kept_out(session: Session, row) -> bool:  # noqa: ANN001 - a note or a document
    """Whether this row is private and this chat is not the one that may read it."""
    return bool(row.is_private) and (row.workspace_id != own_space(session) or not row.workspace_id)


@event.listens_for(Session, "do_orm_execute")
def _hide_private_documents(state) -> None:  # noqa: ANN001
    if state.is_select and state.session.info.get(FOR_AI):
        own = own_space(state.session)
        state.statement = state.statement.options(
            with_loader_criteria(Document, lambda cls: or_(cls.is_private.is_(False), cls.workspace_id == own), include_aliases=True)
        )


def answer_for_ai(session: Session) -> None:
    """The rest of this request reads for an answer: a chat turn."""
    session.info[FOR_AI] = True


@contextmanager
def reading_for_ai(session: Session, on: bool = True) -> Iterator[Session]:
    """One block that reads for the AI (a tool call), or, with `on` False, one that only counts what is left out."""
    before = session.info.get(FOR_AI)
    session.info[FOR_AI] = on
    try:
        yield session
    finally:
        session.info[FOR_AI] = before
