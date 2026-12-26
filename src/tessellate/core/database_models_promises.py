"""What the person said about a promise their notes hold; re-exported by `core/database.py`."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_base import Base, DateTime, stamp


class PromiseMark(Base):
    """A promise marked done, set aside or opened again by hand.

    The promises themselves are read out of the notes each time (`ai/promises.py`), so there is no table of them.
    This holds only the person's word on one: the note, a hash of the sentence, and what they said. A note that turns
    private or is rewritten leaves none of its words here, and a mark whose sentence is gone marks nothing.
    """

    __tablename__ = "promise_marks"
    __table_args__ = (UniqueConstraint("entry_id", "key", name="uq_promise_mark"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    #: A short hash of the sentence (`promises.key_of`).
    key: Mapped[str] = mapped_column(String(24))
    #: "done", "dropped" (not a promise, or no longer one) or "open" (what a later note settled is not settled).
    #: A guess's sentence holds how it turned out instead: "right", "wrong", "partly" or "dropped",
    #: or "asked": the question was seen and has no answer; "guess": the person marked it as one, and it waits for its
    #: day; "not": it was marked so and is none after all.
    state: Mapped[str] = mapped_column(String(12))
    #: When it was said: a note written after it can still raise the promise again, or settle it.
    at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
