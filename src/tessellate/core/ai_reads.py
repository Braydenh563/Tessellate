"""What a session answering for the AI may read: no private document, but in a chat opened inside its own open space.

A private note is refused by each reader (`Entry.is_private` in its query). Documents came later and most readers
did not ask: they were kept out only by their space being private. A space turned ordinary with "Keep it private"
leaves its documents sealed in an ordinary space, and there one attached to a chat, open behind "Summarise this",
named by its title or listed by a tool went to the model in full (audit 1222). One rule on the session, as the bin
has (`database._hide_binned`), so a reader written tomorrow cannot forget it.

A file or picture a private note holds is part of that note, and the Library's tools listed and read it.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import or_
from sqlalchemy.orm import Session, with_loader_criteria

from tessellate.core import private_turn, vault
from tessellate.core.database import Document, MediaUpload, _private_space_ids as private_spaces
from tessellate.core.session_events import on_session

#: `session.info` key: this session answers a chat turn or a tool call.
FOR_AI = "reads_for_ai"
#: The spaces no read reaches (`database._add_workspace_filter`).
SEALED = "sealed_workspaces"


def own_space(session: Session) -> str:
    """The private space this chat was opened inside, while it is open, else "": its own rows are what that chat reads (INBOX 1727)."""
    return (session.info.get("workspace_id") or "") if session.info.get(private_turn.IN_PRIVATE_SPACE) and vault.key() is not None else ""


def kept_out(session: Session, row) -> bool:  # noqa: ANN001 - a note, a document or an upload
    """Whether this row is private and this chat is not the one that may read it."""
    private = row.in_private_note if isinstance(row, MediaUpload) else row.is_private
    return bool(private) and (row.workspace_id != own_space(session) or not row.workspace_id)


@on_session("do_orm_execute")
def _hide_private_rows(state) -> None:  # noqa: ANN001
    if state.is_select and state.session.info.get(FOR_AI):
        own = own_space(state.session)
        state.statement = state.statement.options(
            with_loader_criteria(Document, lambda cls: or_(cls.is_private.is_(False), cls.workspace_id == own), include_aliases=True),
            with_loader_criteria(MediaUpload, lambda cls: or_(cls.in_private_note.is_(False), cls.workspace_id == own), include_aliases=True),
        )


def answer_for_ai(session: Session) -> None:
    """The rest of this request reads for an answer: a chat turn."""
    session.info[FOR_AI] = True


@contextmanager
def reading_for_ai(session: Session, on: bool = True) -> Iterator[Session]:
    """One block that reads for the AI (a tool call), or, with `on` False, one that only counts what is left out.

    A private space is out of it but the one the chat was opened inside, on any session: MCP and background work
    open their own, which no request sealed, and listed a private space's chats as "Private chat" rows."""
    before = session.info.get(FOR_AI), session.info.get(SEALED)
    session.info[FOR_AI] = on
    if on and (shut := {*(before[1] or ()), *(private_spaces(session) - {session.info.get("workspace_id") if vault.key() is not None else None})}):
        session.info[SEALED] = sorted(shut)
    try:
        yield session
    finally:
        session.info[FOR_AI] = before[0]
        session.info.pop(SEALED, None)
        if before[1] is not None:
            session.info[SEALED] = before[1]
