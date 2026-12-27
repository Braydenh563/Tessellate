"""The citation styles a person added, as rows: the one place they are read, written and counted."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core import citation_styles, citations
from tessellate.core.database import CitationStyle, Document


def every(db: Session) -> list[CitationStyle]:
    return db.query(CitationStyle).order_by(CitationStyle.title, CitationStyle.id).all()


def by_slug(db: Session, slug: str) -> CitationStyle | None:
    return db.query(CitationStyle).filter(CitationStyle.slug == slug).one_or_none()


def add(db: Session, title: str, csl: str) -> tuple[CitationStyle, bool]:
    """The style's row, and whether this very file was here already."""
    there = db.query(CitationStyle).filter(CitationStyle.csl == csl).first()
    if there is not None:
        return there, True
    taken = {slug for (slug,) in db.query(CitationStyle.slug)}
    row = CitationStyle(slug=citation_styles.slug(title, taken), title=title, csl=csl)
    db.add(row)
    return row, False


def remove(db: Session, row: CitationStyle) -> None:
    db.delete(row)


def used_by(db: Session, slug: str) -> int:
    """Documents in every space that ask for the style: a style is the notebook's, not a space's."""
    space = db.info.pop("workspace_id", None)
    try:
        return sum(1 for (content,) in db.query(Document.content) if citations.style_of(content or "") == slug)
    finally:
        if space is not None:
            db.info["workspace_id"] = space
