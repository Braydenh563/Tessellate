"""Where a chat's turn goes when it is sent again or late (L-general-6552).

The page keeps an answer it could not save and sends it once the app answers, so the same turn can arrive twice, after
another window's, or after its own half-written row. `turn_key` is the page's own name for one turn: it is written over
its own row wherever that is, and over no other.
"""

from __future__ import annotations

import json
import threading
from datetime import timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Conversation
from tessellate.entry import private_answers

#: How far back a new chat sent again is looked for: its first try was moments before the app went.
RECENT = 20
#: The longest wait believed: a page whose clock was put back or forward says anything.
LONGEST_MS = 90 * 86_400_000
#: Held while a chat is looked for and made: two tabs send one held question at once.
BEGINNING = threading.Lock()


class _Turn(Protocol):
    question: str
    turn_key: str | None
    waited_ms: int | None


def waited(turn: _Turn) -> timedelta:
    """How long the page held this turn: its answer was given that much earlier."""
    return timedelta(milliseconds=max(0, min(turn.waited_ms or 0, LONGEST_MS)))


def _own_row(messages: list[dict], key: str | None) -> int | None:
    """Where this very turn's question stands already, from an earlier send of it."""
    if not key:
        return None
    return next((i - 1 for i in range(len(messages) - 1, 0, -1) if messages[i].get("turn_key") == key), None)


def placed(session: Session, messages: list[dict], pair: list[dict], turn: _Turn, *, last: bool = False) -> list[dict]:
    """`messages` with this turn in it: over its own row, else (`last`: another try at it) over the pair that asked
    this, else at the end. Not simply over the last pair: another window may have asked more since this one was drawn,
    and its turns are not this answer's to write over."""
    at = _own_row(messages, turn.turn_key)
    if at is None and last:
        asked = pair[0]["content"]
        at = next((i for i in range(len(messages) - 2, -1, -2) if messages[i].get("content") == asked), None)
    replaced = [] if at is None else messages[at : at + 2]
    #: Shut since it was asked: the new answer is kept and the held one is not written over, so it goes after.
    if at is None or private_answers.unreadable(session, replaced):
        return [*messages, *pair]
    private_answers.carry(session, replaced, pair[-1])
    return [*messages[:at], *pair, *messages[at + 2 :]]


def earlier(session: Session, turn: _Turn) -> Conversation | None:
    """The chat this turn already began, when its first send landed and the answer to it was lost."""
    if turn.waited_ms is None or not turn.turn_key:
        return None
    recent = session.scalars(select(Conversation).order_by(Conversation.id.desc()).limit(RECENT))
    return next((c for c in recent if _own_row(json.loads(c.messages), turn.turn_key) is not None), None)
