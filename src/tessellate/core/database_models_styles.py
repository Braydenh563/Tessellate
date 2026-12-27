"""The citation styles a person added (a .csl file each), kept in the notebook so every backup holds them."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_base import Base, DateTime, stamp

__all__ = ["CitationStyle"]


class CitationStyle(Base):
    """One added style. `slug` is what a document's `citations:` property says; `csl` is the file as it came.
    Not in a space: a style is a tool, like a saved theme."""

    __tablename__ = "citation_styles"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    csl: Mapped[str] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=stamp)
