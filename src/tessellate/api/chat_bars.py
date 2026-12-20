"""The share-bar block of a counted answer about the notebook's filing (L-chat-717, the owner 2026-12-14:
"can this be shown better and more visually maybe with cards and statistics").

"Most common categories", "top tags" and "most common topics" are counts of notes by category or tag. The
block is a lead sentence and a card per name (count, share of the notebook's notes, newest note's day) that
opens the notes under it; the records column beside it holds the top name's newest notes. Read from the
answer's own facts and the rows (`ai/notebook_stats`), so it is the same with the model on or off
(CHAT_PLAN decision 75).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import answer_layout
from tessellate.ai import notebook_stats as ns
from tessellate.core.database import Category, Entry

#: The answer kinds that are counts of notes by category or tag.
KINDS = ("categories", "tags", "subjects", "topics")
#: How many of the top name's notes the records column holds.
RECORDS = 12
_HEADS = {"category": "Categories", "tag": "Tags"}


def _group(stats: dict) -> str | None:
    """What the kind's facts are named by: a category, a tag, or (the overview's) each fact's own `group`."""
    kind, text = str(stats.get("kind") or ""), str(stats.get("text") or "").lower()
    if kind == "categories":
        return "category"
    return "tag" if kind == "tags" or (kind == "subjects" and "by your tags" in text) else None


def _facts(stats: dict) -> list[dict]:
    """The facts as (label, count, group) rows, in rank order; none for a kind whose names are not filing."""
    fixed = _group(stats)
    rows = [f for f in stats.get("facts") or [] if isinstance(f, dict) and f.get("label") and isinstance(f.get("count"), int)]
    if str(stats.get("kind")) == "topics":
        return [{**f, "group": f.get("group")} for f in rows if f.get("group") in _HEADS]
    return [{**f, "group": fixed} for f in rows] if fixed else []


def _filing(session: Session) -> tuple[int, dict[str, str], dict[str, str]]:
    """Visible notes, and the newest day of each category and tag (ISO dates)."""
    rows = session.execute(ns._visible(select(Entry.tags, Entry.created_at, Category.name).outerjoin(Category, Category.id == Entry.category_id))).all()
    cats: dict[str, str] = {}
    tags: dict[str, str] = {}
    for raw, made, cat in rows:
        day = made.date().isoformat() if made else ""
        if cat:
            cats[cat] = max(cats.get(cat, ""), day)
        for tag in ns._tags_of(raw):
            tags[tag] = max(tags.get(tag, ""), day)
    return len(rows), cats, tags


def _said(day: str) -> str:
    y, m, d = (int(p) for p in day.split("-"))
    from datetime import date

    return f"Newest note {d} {date(y, m, d):%B %Y}"


def _lead(rows: list[dict], total: int) -> str:
    """"Courses & Study leads with 11 of 46 notes." For the overview, then the top tag's line."""
    out = []
    for group in ("category", "tag"):
        top = next((r for r in rows if r["group"] == group), None)
        if top:
            out.append(f"{top['label']} leads with {top['count']} of {total} notes." if group == "category" or len({r["group"] for r in rows}) == 1 else f"The top tag is {top['label']} ({top['count']} notes).")
    return " ".join(out)


def block(session: Session, stats: dict) -> dict | None:
    """The bars block for a counted answer, or None for any other answer or for one name alone."""
    rows = _facts(stats)
    if not rows:
        return None
    total, cats, tags = _filing(session)
    if not total:
        return None
    items = []
    for r in rows:
        newest = (cats if r["group"] == "category" else tags).get(str(r["label"]), "")
        items.append({"label": r["label"], "count": r["count"], "share": r["count"] / total, "meta": _said(newest) if newest else "",
                      "group": _HEADS[r["group"]] if str(stats.get("kind")) == "topics" else "", r["group"]: r["label"]})
    title = {"category": "Categories by notes", "tag": "Tags by notes"}.get(_group(stats) or "", "Categories and tags by notes")
    return answer_layout.bars(title, items, _lead(rows, total))


def top_notes(session: Session, stats: dict) -> list[Entry]:
    """The newest notes under the first name of the answer (its top category, else its top tag)."""
    rows = _facts(stats)
    if not rows:
        return []
    top = rows[0]
    query = ns._visible(select(Entry).order_by(Entry.created_at.desc(), Entry.id.desc()))
    if top["group"] == "category":
        query = query.join(Category, Category.id == Entry.category_id).where(Category.name == top["label"])
        return list(session.scalars(query.limit(RECORDS)))
    #: Tags are stored in one JSON column, so the newest are read until enough carry the tag.
    found: list[Entry] = []
    for entry in session.scalars(query):
        if top["label"] in ns._tags_of(entry.tags):
            found.append(entry)
            if len(found) == RECORDS:
                break
    return found
