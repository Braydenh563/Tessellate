"""Chat and Ask's door to `ai/life_times.py`: a time named by something in the person's life, over their visible notes."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from tessellate.ai import life_times
from tessellate.api import chat_loaders
from tessellate.core import deps
from tessellate.core.config import on_users_clock
from tessellate.repo import chat_pool

log = logging.getLogger("tessellate.chat")
#: The newest notes read for one such question: a move is asked after years later, past the pool other answers read.
NOTE_LIMIT = 6_000


def _dated(notes: list[dict]) -> list[dict]:
    """The notes on the person's own clock: one written at 23:30 is that day's."""
    settings = deps.get_config()
    return [{**n, "created_at": on_users_clock(settings, n["created_at"].replace(tzinfo=timezone.utc)).replace(tzinfo=None)} for n in notes if n["created_at"]]


def _on_the_calendar(thing: str) -> bool:
    """"since March", "before Christmas": a date, which the search's own window reads."""
    from tessellate.search import query

    return query.understand(f"notes {thing}").has_range or query.understand(f"notes since {thing}").has_range


def answer(session: Session, question: str, *, now: datetime) -> life_times.Answer | None:
    """The answer and the notes it stands on, or None: the next reader's question."""
    if not life_times.asks(question):
        return None
    try:
        rows = chat_pool.newest_notes_with_category(session, tuple(chat_loaders._visible()), NOTE_LIMIT)
        return life_times.answer(_dated(chat_loaders._shaped(rows)), question, now, plain=_on_the_calendar)
    except Exception:  # noqa: BLE001  # the older readers answer
        log.exception("chat: the life times reader failed")
        return None


def offer(session: Session, now: datetime, besides: list[str]) -> list[str]:
    """The one starter of this kind, from the notes already in hand and about none the others name, or none."""
    try:
        question = life_times.offer(_dated(chat_loaders._notes(session)), now, " ".join(besides))
    except Exception:  # noqa: BLE001  # the other starters stand in
        log.exception("chat: the life times starter failed")
        return []
    return [question] if question else []
