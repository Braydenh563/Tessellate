"""The `is:` words that no index flag carries (L-general-2065).

The Notes filter box takes `is:linked`, `untagged`, `untitled`, `review` and `private`; the main search read only the
index row's flags, so the same words were "No filter called". They are answered here from the notes themselves, over the
candidates a query already found. Private notes are never indexed, so `private` leaves nothing and the notice says why.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import Category, Entry
from tessellate.entry.filing_check import waiting
from tessellate.search import filed_rows, query as query_understanding
from tessellate.search.index_store import ENTRY_KINDS


def wanted(asked) -> set[str]:  # noqa: ANN001
    return {value.lower() for value in asked.filters.get("is", [])} & set(query_understanding.IS_DERIVED)


def apply(session: Session, rows: list, asked, has_ids) -> list:  # noqa: ANN001
    """The rows that also carry every derived `is:` word the query named."""
    asked_for = wanted(asked)
    if not asked_for:
        return rows
    if "private" in asked_for:
        return []
    if "untagged" in asked_for:
        rows = [row for row in rows if not filed_rows.own_tags(row).strip()]
    if "untitled" in asked_for:
        rows = [row for row in rows if not (row["title"] or "").strip()]
    if "linked" in asked_for:
        rows = _keep(rows, has_ids(session, "link", _note_ids(rows)))
    if "review" in asked_for:
        rows = _keep(rows, review_ids(session, _note_ids(rows)))
    return rows


def _note_ids(rows: list) -> list[int]:
    return [row["ref_id"] for row in rows if row["kind"] in ENTRY_KINDS]


def _keep(rows: list, ids: set[int]) -> list:
    return [row for row in rows if row["ref_id"] in ids]


def review_ids(session: Session, entry_ids: list[int]) -> set[int]:
    """Which of these notes wait for a look at their filing (`filing_check.waiting`): the Notes filter's `is:review`,
    `entryNeedsReview` in notes-list.js."""
    if not entry_ids:
        return set()
    return set(session.scalars(select(Entry.id).outerjoin(Category, Entry.category_id == Category.id).where(Entry.id.in_(entry_ids), waiting())))
