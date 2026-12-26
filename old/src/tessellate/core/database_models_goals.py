"""What a goal or a step is about; re-exported by `core/database.py`."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_base import Base, DateTime, stamp


class GoalNote(Base):
    """A note a goal, or one of its steps (`item_id`, null for the goal), points to (L-chat-279)."""

    __tablename__ = "goal_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int | None] = mapped_column(Integer, default=None)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)


class GoalLink(Base):
    """A goal's link to a document, a bookmark, a person or another kept thing (L-general-5404); `GoalNote` holds its
    notes, boards and maps. `ref_id` is the thing's own id, which is never handed out twice (`PermanentIds`), so a link
    whose thing was deleted for good names nothing."""

    __tablename__ = "goal_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"), index=True)
    #: The step it is on, or null for the goal itself.
    item_id: Mapped[int | None] = mapped_column(Integer, default=None)
    kind: Mapped[str] = mapped_column(String(12))
    ref_id: Mapped[int] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
