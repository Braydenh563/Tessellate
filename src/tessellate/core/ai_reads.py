"""What a session answering for the AI may read: no private document, but in a chat opened inside its own open space.

A private note is refused by each reader (`Entry.is_private` in its query). Documents came later and most readers
did not ask: they were kept out only by their space being private. A space turned ordinary with "Keep it private"
leaves its documents sealed in an ordinary space, and there one attached to a chat, open behind "Summarise this",
named by its title or listed by a tool went to the model in full (audit 1222). One rule on the session, as the bin
has (`database._hide_binned`), so a reader written tomorrow cannot forget it.

A file or picture a private note holds is part of that note, and the Library's tools listed and read it.

A chat turn also reads what Notes shows (L-chat-11501): no archived note and no draft, unless its words ask for them
(`as_notes_show`). It quoted both. Only a read that carries a note's words is narrowed, so a count keeps the one
definition every count has (`manager.count_notes`), and a tool call keeps its own rules.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, with_loader_criteria

from tessellate.core import private_turn, vault
from tessellate.core.database import Document, Entry, MediaUpload
from tessellate.core.session_events import on_session

#: `session.info` key: this session answers a chat turn or a tool call.
FOR_AI = "reads_for_ai"
#: `session.info` key: (archived asked, drafts asked, ids handed over by the person), set for a chat turn.
SHOWN = "reads_as_notes_show"
_ARCHIVE = re.compile(r"\b(?:un)?archiv(?:e|es|ed|ing)\b", re.I)
#: "draft a message to Sara" asks for no draft.
_DRAFTS = re.compile(r"\bdrafts\b|\b(?:my|the|that|which|any) draft\b", re.I)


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
        _narrow_to_shown(state)
        state.statement = state.statement.options(
            with_loader_criteria(Document, lambda cls: or_(cls.is_private.is_(False), cls.workspace_id == own), include_aliases=True),
            with_loader_criteria(MediaUpload, lambda cls: or_(cls.in_private_note.is_(False), cls.workspace_id == own), include_aliases=True),
        )


def _reads_words(statement) -> bool:  # noqa: ANN001
    """Whether a select brings back a note's words, not only its ids or a count."""
    described = getattr(statement, "column_descriptions", ())  # a union has none, and reads ids
    return any(d.get("entity") is Entry and (d.get("type") is Entry or d.get("name") == "content") for d in described)


def _narrow_to_shown(state) -> None:  # noqa: ANN001
    shown = state.session.info.get(SHOWN)
    if not shown or not _reads_words(state.statement):
        return
    archived, drafts, handed = shown
    kept = ([] if archived else [Entry.archived_at.is_(None)]) + ([] if drafts else [Entry.is_draft.is_(False)])
    if kept:
        state.statement = state.statement.options(with_loader_criteria(Entry, or_(and_(*kept), Entry.id.in_(handed)), include_aliases=True))


def as_notes_show(session: Session, asked: str, handed: list[int]) -> None:
    """The rest of this chat turn reads the notes Notes lists, those `asked` for by name, and those `handed` over."""
    session.info[SHOWN] = (bool(_ARCHIVE.search(asked)), bool(_DRAFTS.search(asked)), tuple(handed))


def answer_for_ai(session: Session) -> None:
    """The rest of this request reads for an answer: a chat turn."""
    session.info[FOR_AI] = True


@contextmanager
def reading_for_ai(session: Session, on: bool = True) -> Iterator[Session]:
    """One block that reads for the AI (a tool call), or, with `on` False, one that only counts what is left out."""
    before, shown = session.info.get(FOR_AI), session.info.pop(SHOWN, None)
    session.info[FOR_AI] = on
    try:
        yield session
    finally:
        session.info[FOR_AI], session.info[SHOWN] = before, shown
