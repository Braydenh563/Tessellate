"""The reads the chat's context pool makes over notes, pictures and categories (L-world-class-918).

Each answers rows or a query piece; the pool keeps the choosing. See
`repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from tessellate.core.database import (
    LIKE_ESCAPE,
    Category,
    Conversation,
    Entry,
    MediaUpload,
    User,
    like_escape,
)
from tessellate.core.database_models_more import AuditLog
from tessellate.entry import people_names


def glossary_key(session: Session) -> tuple:
    """(live note count, latest update): changes when any note does."""
    live = Entry.is_deleted == False  # noqa: E712
    return tuple(session.execute(select(func.count(Entry.id), func.max(Entry.updated_at)).where(live)).one())


def live_texts(session: Session) -> list[str]:
    """The text of every note not in the bin."""
    return list(session.execute(select(Entry.content).where(Entry.is_deleted == False)).scalars())  # noqa: E712


def category_ids_named(patterns: Iterable[str]):  # noqa: ANN201
    """A subquery of the categories whose lower-cased name matches any LIKE pattern."""
    return select(Category.id).where(
        or_(*(func.lower(Category.name).like(pattern, escape=LIKE_ESCAPE) for pattern in patterns))
    )


def outstanding(session: Session, clauses: list, limit: int) -> list[Entry]:
    """Newest ordinary notes matching any of these clauses (no bin, archived or private notes, no boards)."""
    return list(
        session.scalars(
            select(Entry)
            .where(Entry.is_deleted == False, Entry.archived_at.is_(None), Entry.is_private == False, Entry.is_board == False, or_(*clauses))  # noqa: E712
            .order_by(Entry.created_at.desc())
            .limit(limit)
        )
    )


def filed_under(session: Session, clauses: list, limit: int) -> list[Entry]:
    """Newest notes (no bin, archived or private ones) matching any of these clauses: a topic read whole counts no
    archived note (L-general-526; L-chat-7404, "20 April" from an archived quote in a Work summary)."""
    return list(
        session.scalars(
            select(Entry)
            .where(Entry.is_deleted == False, Entry.archived_at.is_(None), Entry.is_private == False, or_(*clauses))  # noqa: E712
            .order_by(Entry.created_at.desc())
            .limit(limit)
        )
    )


def picture_filenames(session: Session, words: list[str], limit: int) -> list[str]:
    """Filenames of pictures whose caption or read text has every word."""
    said = func.lower(
        func.coalesce(MediaUpload.caption, "")
        + " "
        + func.coalesce(MediaUpload.vision_ocr_text, "")
        + " "
        + func.coalesce(MediaUpload.ocr_text, "")
    )
    return list(
        session.scalars(
            select(MediaUpload.filename)
            .where(*(said.like(f"%{like_escape(w)}%", escape=LIKE_ESCAPE) for w in words))
            .limit(limit)
        )
    )


def notes_naming(session: Session, names: list[str], limit: int) -> list[Entry]:
    """Notes (not in the bin) whose text names one of these files."""
    holding = or_(*(Entry.content.like(f"%{like_escape(name)}%", escape=LIKE_ESCAPE) for name in names))
    return list(session.scalars(select(Entry).where(Entry.is_deleted == False, holding).limit(limit)))  # noqa: E712


def titled_like(session: Session, core: str, limit: int) -> list[Entry]:
    """Live, non-private notes whose heading line contains `core`."""
    return list(
        session.scalars(
            select(Entry)
            .where(
                Entry.content.ilike(f"#%{like_escape(core)}%", escape=LIKE_ESCAPE),
                Entry.is_deleted.is_(False),
                Entry.deleted_at.is_(None),
                Entry.is_private.is_(False),
            )
            .limit(limit)
        )
    )


def existing_ids(session: Session, ids: list[int]) -> set[int]:
    """Of these note ids, the ones that exist."""
    return set(session.scalars(select(Entry.id).where(Entry.id.in_(ids))))


def category_note_ids(session: Session, name: str, limit: int) -> list[int]:
    """Newest ordinary note ids filed in the category of this name (case-blind)."""
    return list(
        session.execute(
            select(Entry.id)
            .join(Category, Entry.category_id == Category.id)
            .where(Entry.is_deleted == False, Entry.is_private == False, func.lower(Category.name) == name.lower())  # noqa: E712
            .order_by(Entry.created_at.desc())
            .limit(limit)
        ).scalars()
    )


def containing_text(session: Session, name: str, limit: int) -> list[Entry]:
    """Newest live, non-private notes whose text contains `name` (case-blind)."""
    return list(
        session.execute(
            select(Entry)
            .where(
                Entry.is_deleted == False,  # noqa: E712
                Entry.is_private == False,  # noqa: E712
                Entry.content.ilike(f"%{like_escape(name)}%", escape=LIKE_ESCAPE),
            )
            .order_by(Entry.created_at.desc())
            .limit(limit)
        ).scalars()
    )


def add_ask_turn(session: Session, turn: Any) -> None:
    """Add one Ask history row (the caller commits)."""
    session.add(turn)


def chats_matching(session: Session, clause: Any, limit: int) -> list[Conversation]:
    """Newest-touched saved chats matching this clause."""
    return list(
        session.scalars(select(Conversation).where(clause).order_by(Conversation.updated_at.desc()).limit(limit)).all()
    )


def word_known(session: Session, word: str) -> bool:
    """Whether a note's text (the search index) or a person or place names this word."""
    if session.execute(
        text("SELECT 1 FROM entries_fts WHERE entries_fts MATCH :w LIMIT 1"), {"w": f'"{word}"'}
    ).first() is not None:
        return True
    return people_names.holder(session, word) is not None


def newest_contents(session: Session, filters: tuple, limit: int) -> list[tuple]:
    """(content,) of the newest notes passing these filters."""
    return list(session.execute(select(Entry.content).where(*filters).order_by(Entry.created_at.desc()).limit(limit)).all())


def newest_notes_with_category(session: Session, filters: tuple, limit: int) -> list[tuple]:
    """Rows of the newest notes passing these filters, with their category name and the time their text last changed."""
    return list(
        session.execute(
            select(
                Entry.id, Entry.content, Entry.created_at, Category.name, Entry.archived_at, Entry.is_draft, Entry.tags, Entry.edited_at
            )
            .outerjoin(Category, Entry.category_id == Category.id)
            .where(*filters)
            .order_by(Entry.created_at.desc())
            .limit(limit)
        ).all()
    )


def notes_holding(session: Session, filters: tuple, probes: Iterable[str] = ()) -> list[tuple]:
    """(id, content, written, last changed, brought in from elsewhere) of every note passing these filters whose text
    holds one of `probes`: however old, since "when did we move house" is asked years after. No probes: every one, for
    sealed text, which holds none."""
    brought = or_(Entry.source_path != "", Entry.source_url.is_not(None), Entry.source_title.is_not(None), Entry.origin_document_id.is_not(None))
    holds = [Entry.content.like(f"%{like_escape(p)}%", escape=LIKE_ESCAPE) for p in probes]
    wanted = (*filters, *([or_(*holds)] if holds else []))
    return list(session.execute(select(Entry.id, Entry.content, Entry.created_at, Entry.edited_at, brought).where(*wanted)).all())


def open_box_notes_outside(session: Session, filters: tuple, seen_ids: list[int]) -> list[tuple]:
    """Live notes holding an unticked box that are not among `seen_ids` (the newest-notes pool), newest first: the
    rows a count of open items reads past the pool's cap (L-general-526). Archived notes are in no count."""
    return list(
        session.execute(
            select(Entry.id, Entry.content, Entry.created_at, Category.name, Entry.archived_at, Entry.is_draft, Entry.tags, Entry.edited_at)
            .outerjoin(Category, Entry.category_id == Category.id)
            .where(*filters, Entry.archived_at.is_(None), Entry.content.like("%[ ]%"), Entry.id.not_in(seen_ids))
            .order_by(Entry.created_at.desc())
        ).all()
    )


def newest_notes(session: Session, filters: tuple, limit: int) -> list[Entry]:
    """The newest notes passing these filters."""
    return list(session.scalars(select(Entry).where(*filters).order_by(Entry.created_at.desc()).limit(limit)))


def ask_log(session: Session, actions: tuple[str, ...], surface: str, limit: int) -> list[AuditLog]:
    """The newest audit rows of these actions on one surface."""
    return list(
        session.scalars(
            select(AuditLog)
            .where(AuditLog.action.in_(actions), AuditLog.entity_type == surface)
            .order_by(AuditLog.id.desc())
            .limit(limit)
        )
    )


def has_user(session: Session) -> bool:
    """Whether a password has been set (a user row exists)."""
    return session.scalar(select(User.id)) is not None
