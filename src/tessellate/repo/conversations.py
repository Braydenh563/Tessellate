"""The chats' rows: the sidebar list, the search scan and the quiet writes (L-world-class-820).

`api/routes_conversations.py` shapes these into summaries and turns. See
`repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Attachment, Conversation, Entry, impersonate_workspace
from tessellate.core.sealed_writes import seal_values

#: Newest first, pinned on top; the id breaks ties so two chats sharing an
#: `updated_at` cannot swap places between two pages.
ORDER = (
    Conversation.pinned.desc(),
    Conversation.updated_at.desc(),
    Conversation.id.desc(),
)

#: Archived chats are kept but out of the way (the Library's Shelved filter reads them).
LIVE = Conversation.archived_at.is_(None)


def live_page(session: Session, limit: int, offset: int) -> tuple[int, list[Conversation]]:
    total = session.scalar(select(func.count(Conversation.id)).where(LIVE)) or 0
    rows = list(session.scalars(select(Conversation).where(LIVE).order_by(*ORDER).limit(limit).offset(offset)))
    return total, rows


def search_candidates(session: Session, like: str, scan_cap: int) -> list[Conversation]:
    """A cheap prefilter that over-matches (JSON keys count as text); the caller checks properly."""
    return list(
        session.scalars(
            select(Conversation)
            .where(
                LIVE,
                Conversation.title.ilike(like, escape=LIKE_ESCAPE) | Conversation.messages.ilike(like, escape=LIKE_ESCAPE),
            )
            .order_by(*ORDER)
            .limit(scan_cap)
        )
    )


def set_quietly(session: Session, conversation: Conversation, **values) -> None:  # noqa: ANN003
    """A Core UPDATE that names `updated_at` itself, so `onupdate` does not fire.

    Pinning, archiving and a saved follow-up are organising, not using: an
    explicit value beats `onupdate`, which assigning the same value back
    through the ORM does not (an unchanged column is left out of the SET).

    A Core UPDATE goes past the hook that seals a private space's rows at the
    flush, so what it writes to one is sealed here (L-general-3833).
    """
    values = seal_values(session, conversation, values)
    session.execute(
        update(Conversation)
        .where(Conversation.id == conversation.id)
        .values(**values, updated_at=conversation.updated_at)
    )


def add(session: Session, conversation: Conversation) -> Conversation:
    """Add a chat and flush for its id; the caller logs the event and commits."""
    session.add(conversation)
    session.flush()
    return conversation


def delete(session: Session, conversation: Conversation) -> None:
    """Delete a chat; the caller keeps its Undo row, logs the event and commits."""
    session.delete(conversation)


def exists(session: Session, conversation_id: int) -> bool:
    table = Conversation.__table__
    return bool(session.execute(select(table.c.id).where(table.c.id == conversation_id)).first())


def twin(session: Session, chat: Conversation) -> bool:
    """Whether the same chat is here under another id: a notebook folder brought in again makes it anew, and is matched
    the same way (`entry/folder_rest.py`)."""
    began = session.scalars(select(Conversation).where(Conversation.created_at == chat.created_at))
    return any((one.title, one.sealed_title) == (chat.title, chat.sealed_title) for one in began)


def attachments_by_ids(session: Session, ids: Iterable[int]) -> list[Attachment]:
    ids = list(ids)
    return session.query(Attachment).filter(Attachment.id.in_(ids)).all() if ids else []


def entries_by_ids(session: Session, ids: Iterable[int]) -> list[Entry]:
    ids = list(ids)
    return session.query(Entry).filter(Entry.id.in_(ids)).all() if ids else []


def in_folder(session: Session, name: str) -> list[Conversation]:
    """Every chat filed under a folder name, archived ones too (a folder's delete or rename moves them all).
    Compared here, not in SQL: a private space's names are sealed on their rows."""
    ids = [i for i, folder in session.execute(select(Conversation.id, Conversation.folder).where(Conversation.folder != "")) if folder == name]
    return [chat for i in sorted(ids) if (chat := session.get(Conversation, i)) is not None]


def folders_only_in(session: Session, space_id: str) -> set[str]:
    """The folder names this space's chats wear and no other space's does, whichever space the request is in."""
    with impersonate_workspace(session, ""):
        rows = session.execute(select(Conversation.workspace_id, Conversation.folder).where(Conversation.folder != "")).all()
    return {f for s, f in rows if f and s == space_id} - {f for s, f in rows if s != space_id}


def folder_counts(session: Session) -> dict[str, int]:
    """Live chats per folder name; the unfiled ones are left out."""
    counts: dict[str, int] = {}
    for (folder,) in session.execute(select(Conversation.folder).where(LIVE, Conversation.folder != "")):
        if folder:
            counts[folder] = counts.get(folder, 0) + 1
    return counts


def fork_counts(session: Session, ids: Iterable[int]) -> dict[int, int]:
    """How many chats were forked from each of these (L-chat-1654), archived ones included."""
    ids = list(ids)
    if not ids:
        return {}
    rows = session.execute(
        select(Conversation.forked_from_id, func.count(Conversation.id))
        .where(Conversation.forked_from_id.in_(ids))
        .group_by(Conversation.forked_from_id)
    )
    return {parent: count for parent, count in rows}


def forked_from(session: Session, ids: Iterable[int]) -> list[Conversation]:
    """The chats forked from any of these, oldest first (the tree's one level down)."""
    ids = list(ids)
    if not ids:
        return []
    return list(session.scalars(select(Conversation).where(Conversation.forked_from_id.in_(ids)).order_by(Conversation.id)))


def get(session: Session, conversation_id: int) -> Conversation | None:
    return session.get(Conversation, conversation_id)
