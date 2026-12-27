"""The paging and wording steps of `list_notes`, split out of `tool_read._list_notes`.

One step per function (the tag page, the "no such category" hint, the filter
description) so the tool itself reads as filter, page, describe.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.ai.tools._common import _listed
from tessellate.core import mcp_scope
from tessellate.core.database import LIKE_ESCAPE, Category, Entry, like_escape
from tessellate.entry import manager, manager_categories


def page_of_notes(session: Session, filters: list, tag: str, offset: int, limit: int) -> tuple[list, int, bool]:
    """The page of notes, the count matching, and whether more follow."""
    query = select(Entry).where(*_listed(*filters))
    rows = list(
        session.scalars(
            query.order_by(Entry.created_at.desc(), Entry.id.desc())
            # Over-fetch when a tag filter is on, because the exact tag match
            # below can only remove rows, never add them.
            .offset(offset).limit(limit + 1 if not tag else (limit + 1) * 4)
        )
    )
    if tag:
        wanted = tag.lower()
        rows = [e for e in rows if wanted in {t.lower() for t in manager.entry_tags(e)}]
    has_more = len(rows) > limit
    rows = rows[:limit]
    if not tag:
        return rows, session.scalar(select(func.count(Entry.id)).where(*_listed(*filters))) or 0, has_more
    # An exact count needs the same per-row check, so it can't be a
    # SQL count(). Cheap enough: tags, not content.
    total = sum(
        1
        for e in session.scalars(select(Entry).where(*_listed(*filters)))
        if tag.lower() in {t.lower() for t in manager.entry_tags(e)}
    )
    return rows, total, offset + len(rows) < total


def category_exists(session: Session, name: str) -> bool:
    """Is `name` a category (any case) or the uncategorised bucket?"""
    if name == manager.UNCATEGORISED:
        return True
    return session.scalar(select(Category.id).where(func.lower(Category.name) == name.lower())) is not None


#: How many notes a guessed category's word is looked up for: enough to answer from, few enough for a small window.
MENTIONS = 5


def mentioning(session: Session, word: str) -> list[Entry]:
    """The newest notes that say `word`, for a model that took a subject for a category ("allotment")."""
    clause = Entry.content.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE)
    return list(session.scalars(select(Entry).where(*_listed(clause)).order_by(Entry.created_at.desc(), Entry.id.desc()).limit(MENTIONS)))


def unknown_category_hint(session: Session, category: str, mentioned: bool = False) -> str | None:
    """A name that is not a category matches nothing, on purpose; a model
    that guessed "notes" needs to be told that, and shown the real ones, or the notes that say the word."""
    #: A scoped token (core/mcp_scope.py) is never told the names outside its scope.
    if category_exists(session, category) or mcp_scope.current.get() is not None:
        return None
    if mentioned:
        return f"There is no category called “{category}”. The notes given here are the ones that say the word: answer from them."
    known = ", ".join(f"“{c['name']}”" for c in manager_categories.all_categories(session)[:12])
    return (
        f"There is no category called “{category}”, so nothing matched. "
        + (f"The categories that exist are {known}. " if known else "")
        + "The notes given with the request may still answer it; else call search_notes with the words it is about."
    )


def describe_filters(category: str, tag: str, span: str) -> str:
    """"Work, #golf, this week": the step's own words for the window, never a
    day count ("last 6 days" for "this week" on a Saturday, L-chat-299)."""
    return ", ".join(part for part in (category, f"#{tag}" if tag else "", span) if part)


def span_facts(session: Session, base: list, tag: str, since: object, pairs: list[tuple[dict, Entry]], total: int) -> dict:
    """What a `since` listing adds (L-chat-299): the window in words, each
    note's written day, which notes were only edited in it, how many were
    written in it, and, when it holds none, the newest notes written before
    it, so "what did I write this week" can say none and still show the
    latest with their real dates. `base` is every filter but the window."""
    from tessellate.ai.tools._common import _note_summary, _since_clause, _since_said, _since_window, written_on

    bounds = _since_window(since)
    if bounds is None:
        return {}
    low = bounds[0]
    for summary, entry in pairs:
        summary["written"] = written_on(entry)
        if entry.created_at is not None and entry.created_at.replace(tzinfo=None) < low:
            summary["written_earlier"] = True
    written_only = [*base, _since_clause(since, (Entry.created_at,))]
    facts: dict = {"span": _since_said(since), "written_matching": page_of_notes(session, written_only, tag, 0, 1)[1]}
    if not total:
        before = page_of_notes(session, [*base, Entry.created_at < low], tag, 0, 3)[0]
        facts["newest_before"] = [{**_note_summary(session, e), "written": written_on(e)} for e in before]
    return facts


def count_matching(session: Session, query: str) -> dict:
    """Notes that match the words, nothing else (L-chat-373). A query used to be
    ignored, so the notebook's total came back as the matches. The newest-notes
    fallback of a search that found nothing is not a match, a note only linked
    to a match is not one, and a private note is never counted for a plain ask."""
    from tessellate.ai import note_recency
    from tessellate.core import deps
    from tessellate.search import search_manager

    found = search_manager.retrieve_detailed(session, query, deps.get_embeddings(), limit=500)
    fell_back = found.mode == "recent" and note_recency.recency(query, bare=True) is None
    hits = [] if fell_back else [
        e for e in found.entries
        if not e.is_private and not e.is_deleted and e.id not in found.connected_ids and mcp_scope.in_scope(e.id)
    ]
    clipped = query if len(query) <= 40 else query[:39] + "…"
    return {"query": query, "count": len(hits), "label": f"ph:list-numbers Counted notes matching “{clipped}”"}
