"""**The one answerer for what the person did and how much** (L-world-class-937).

The review digest, the recent and windowed recaps, the boards listing and the
new-since counts, tried in that order, no model. The Ask tab
(`api/chat_service_retrieve._activity`) and the Statistics page's Ask box
(`ai/stats_ask.ask`) both call `answer`, so the two boxes agree.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import activity, activity_new, activity_recent, capability, review_digest
from tessellate.ai.stat_answer import StatAnswer


def answer(question: str, session: Session, now: datetime) -> StatAnswer | None:
    """The first own-activity answer to `question`, or None when it is not one."""
    if capability.asks_changes(question):
        return None  # "what can you change?" asks about Atlas, not what changed
    return (
        review_digest.answer(question, session, now)
        or activity_recent.answer(question, session, now)
        or activity.answer(question, session, now=now)
        or activity.boards(question, session, now)
        or activity_new.answer(question, session, now)
    )
