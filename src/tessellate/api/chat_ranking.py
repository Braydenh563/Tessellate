"""A ranked count's cards and its records (L-chat-717)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.ai import slash_more, stats_ranked
from tessellate.repo import notes as notes_repo

#: A counted answer's facts drawn as a bar of counts (decision 59, step 2):
#: the stats kinds whose facts are a count per name, and what a bar names.
STATS_BY = {"tags": "tag", "categories": "category", "subjects": "tag"}


def stats_ranking(stats: dict) -> dict | None:
    """A ranked count as cards: a `panel` event `ranking`, one card per name with its count, its share and the date
    of its newest note (`stats_ranked.ranked`); None for a count with no share, which stays a chart."""
    by = STATS_BY.get(str(stats.get("kind") or ""))
    rows = [{k: f[k] for k in ("label", "count", "share", "newest") if k in f} for f in stats.get("facts") or [] if isinstance(f, dict) and "share" in f]
    if by is None or len(rows) < 2:
        return None
    return {"type": "panel", "panel": "ranking", "by": by, "title": f"Notes per {by}", "rows": rows}


def listed_cards(session: Session, by: str, limit: int) -> dict | None:
    """The cards for the most used tags or categories listed from the tables, the same ones the count in words draws."""
    entry, visible = slash_more._notes()  # noqa: SLF001
    counts = slash_more.tag_counts(session).most_common(limit) if by == "tag" else slash_more.category_counts(session)[0][:limit]
    facts = stats_ranked.ranked(session, by, [(str(n), int(c)) for n, c in counts], session.scalar(select(func.count(entry.id)).where(*visible)) or 0)
    return stats_ranking({"kind": "tags" if by == "tag" else "categories", "facts": facts})


def ranked_rows(session: Session, stats: dict | None, have: set[int]) -> list:
    """The notes of a ranked count's leader, so Matching records is never "No matching records" beside it; never a
    private or deleted note, never one already in `have`."""
    from tessellate.api.entry_out import to_out_bulk  # avoids a route-module cycle

    facts = [f for f in (stats or {}).get("facts") or [] if isinstance(f, dict) and f.get("ids")]
    ids = [int(i) for i in (facts[0]["ids"] if facts else []) if int(i) not in have]
    found = [e for e in map(lambda i: notes_repo.find(session, i), ids) if e is not None and not (e.is_deleted or e.is_private)]
    return list(to_out_bulk(session, found))
