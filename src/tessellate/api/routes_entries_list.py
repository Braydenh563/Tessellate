"""`GET /api/entries` list views, carved out of routes_entries.py (L-world-class-916)."""

from __future__ import annotations

from fastapi import HTTPException, Response
from sqlalchemy.orm import Session

from tessellate.api import entry_out, paging
from tessellate.entry.schemas import EntryOut
from tessellate.entry import listing

ENTRIES_BY_IDS_MAX = 200


def _note_ids(ids: str, aside: bool) -> list[int]:
    """`?ids=` as numbers (FE-05): at most ENTRIES_BY_IDS_MAX, and only from the notes list."""
    parts = [part.strip() for part in ids.split(",") if part.strip()]
    if not all(part.isdigit() for part in parts) or len(parts) > ENTRIES_BY_IDS_MAX:
        raise HTTPException(
            status_code=422,
            detail=f"Ask for up to {ENTRIES_BY_IDS_MAX} note ids, as numbers.",
        )
    if aside:
        raise HTTPException(status_code=422, detail="Note ids are read from the notes list only.")
    return [int(part) for part in parts]


def _semantic_rows(
    response: Response, session: Session, q: str, deleted: bool, archived: bool, boards: str, preview: int
) -> list[EntryOut]:
    """`?semantic=true&q=...`: the vector path, 503 while the index is not ready."""
    try:
        matched = listing.semantic(session, q, deleted=deleted, archived=archived, boards=boards)
    except listing.SemanticNotReady as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    response.headers["X-Total-Count"] = str(len(matched))
    return entry_out.previewed(entry_out.to_out_bulk(session, matched), preview)


def _list_view(
    response: Response, session: Session, *, ids: str, q: str, deleted: bool, archived: bool,
    boards: str, limit: int, offset: int, cursor: str | None,
) -> tuple[list, int]:
    """`(notes, total)` for the view the query names: by ids, a text match, the bin or archive, or the plain page."""
    if ids:
        return listing.by_ids(session, _note_ids(ids, deleted or archived), boards=boards)
    if q and not (deleted or archived):
        #: The filter box's literal match over whole bodies, in list order and paged (L810).
        found_text = listing.text_match(session, q, boards=boards, offset=offset, limit=limit)
        if found_text is not None:
            return found_text
    if deleted or archived:
        page = paging.resolve(response, offset=offset, limit=limit, cursor=cursor)
        entries, total = listing.bin_page(session, deleted=deleted, limit=limit, offset=page.offset)
        page.finish(len(entries), total)
        return entries, total
    after_key = paging.read_keyset(cursor, 3) if cursor else None
    found = listing.notes_page(session, limit=limit, offset=offset, boards=boards, after=after_key)
    if found.next_key is not None:
        response.headers[paging.NEXT_CURSOR] = paging.keyset_cursor(found.next_key)
    return found.entries, found.total
