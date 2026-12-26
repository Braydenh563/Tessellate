"""The `is:` words that no index flag carries (L-general-2065).

The Notes filter box takes `is:linked`, `untagged`, `untitled`, `review` and `private`; the main search read only the
index row's flags, so the same words were "No filter called". They are answered here from the notes themselves, over the
candidates a query already found. Private notes are never indexed, so `private` leaves nothing and the notice says why.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.database import UNCATEGORISED, Category, Entry
from tessellate.entry.filing_check import unsure_filing
from tessellate.search import filed_rows
from tessellate.search import query as query_understanding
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
    """Which of these notes' filings are unsure (`manager.unsure_filing`) or left in Uncategorised and nobody has
    settled: the Notes filter's `is:review`, `entryNeedsReview` in notes-list.js."""
    if not entry_ids:
        return set()
    found = session.execute(
        select(Entry.id, unsure_filing(), Category.name, Entry.user_filed, Entry.is_draft, Entry.filing_state)
        .outerjoin(Category, Entry.category_id == Category.id)
        .where(Entry.id.in_(entry_ids))
    )
    return {
        entry_id
        for entry_id, unsure, category, user_filed, is_draft, state in found
        if not (user_filed or is_draft or state == "pending")
        and (unsure or category in (None, UNCATEGORISED))
    }
