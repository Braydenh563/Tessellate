"""The spaced-repetition schedule table (L-chat-828); re-exported by `core/database.py`."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_base import Base, DateTime, stamp


class ReviewCard(Base):
    """When one question from one note is next due (L-chat-828, the spaced-repetition queue).

    Only the schedule is kept: the question and answer are read out of the note again at review time
    (`ai/study.cards`, matched by `key`), so a note that turns private, is deleted or is rewritten
    never leaves its words in this table, and a card whose question left the note drops out.
    """

    __tablename__ = "review_cards"
    __table_args__ = (UniqueConstraint("entry_id", "key", name="uq_review_card"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    #: A short hash of the question's words (`study.card_key`).
    key: Mapped[str] = mapped_column(String(24))
    due: Mapped[datetime] = mapped_column(DateTime, default=stamp, index=True)
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    ease: Mapped[float] = mapped_column(Float, default=2.5)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    last_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
