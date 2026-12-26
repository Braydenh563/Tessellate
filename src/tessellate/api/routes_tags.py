"""Tag manager endpoints: see, rename, merge and delete tags across notes, and
add or remove tags on a chosen set of notes.

Every write here is one transaction, records a revision and an `edited` event
per note it touched (the way `PUT /entries/{id}` does, so each note's history
shows it), and answers with `before`: the tags each changed note had, which is
what `POST /tags/restore` takes to undo it in one transaction too."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from typing import Literal
from sqlalchemy.orm import Session

from tessellate.api import bounds
from tessellate.core.deps import get_session
from tessellate.entry import saved_words
from tessellate.entry.tagnames import normalise_tags
from tessellate.repo import library_meta
from tessellate.repo import tags as tags_repo

router = APIRouter(prefix="/tags", tags=["tags"])


class RenameBody(BaseModel):
    old: str = Field(min_length=1)
    new: bounds.name_of(60)


class DeleteBody(BaseModel):
    #: One tag (`name`) or several (`names`), taken off in one transaction.
    name: str = ""
    names: list[str] = Field(default_factory=list, max_length=200)


#: How many tags one response carries. Higher than the other page sizes on
#: purpose: this list feeds a tag cloud and a filter picker, and a picker
#: showing the first page of your tags is a picker that has lost some, so the
#: cap is a guard against a pathological notebook rather than a page anyone
#: is expected to walk. `X-Total-Count` is what says it was reached.
TAGS_PAGE_SIZE = 1000


@router.get("")
def list_tags(
    response: Response,
    limit: int = Query(default=TAGS_PAGE_SIZE, ge=1, le=5000),
    session: Session = Depends(get_session),
) -> dict[str, int]:
    """Every tag in use → how many things carry it, notes and the rest (most used first)."""
    found, total = tags_repo.page(session, limit=limit, elsewhere=library_meta.tag_counts(session))
    response.headers["X-Total-Count"] = str(total)
    return found


@router.get("/overview")
def tags_overview(session: Session = Depends(get_session)) -> dict[str, dict[str, int]]:
    """What the tag manager draws: `counts` as `GET /tags`, `elsewhere` (of those, how many are not notes: documents,
    files, recordings and bookmarks) and `families` (a tag with others nested under it, and how many things have any)."""
    lists = library_meta.tag_lists(session)
    elsewhere = Counter(tag for tags in lists for tag in set(tags))
    return {
        "counts": dict(Counter(tags_repo.counts(session)) + elsewhere),
        "elsewhere": dict(elsewhere),
        "families": tags_repo.families(session, lists),
    }


class MergeBody(BaseModel):
    names: list[str] = Field(min_length=1, max_length=200)
    into: str = Field(min_length=1, max_length=60)


class BulkBody(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=5000)
    add: list[str] = Field(default_factory=list, max_length=100)
    remove: list[str] = Field(default_factory=list, max_length=100)


class RestoreBody(BaseModel):
    #: JSON object keys are strings; they are note ids.
    notes: dict[int, list[str]] = Field(max_length=5000)
    #: `library` as the write answered it: tags by row id, by kind (`library_meta.MODELS` and bookmark).
    library: dict[str, dict[int, list[str]]] = Field(default_factory=dict, max_length=len(library_meta.MODELS) + 1)


def _answer(before: dict[int, list[str]], library: dict[str, dict[int, list[str]]] | None = None, skipped: int = 0, queries: dict | None = None) -> dict:
    """`changed` counts notes, `also` the documents, files and bookmarks that followed, when any did, `skipped` the
    private items left alone because private notes are locked, `queries` the saved searches that followed a new name."""
    answer = {"changed": len(before), "before": {str(i): tags for i, tags in before.items()}}
    if library:
        answer |= {"also": sum(len(rows) for rows in library.values()), "library": library}
    if skipped:
        answer["skipped"] = skipped
    if queries:
        answer["queries"] = queries
    return answer


@router.post("/rename")
def rename_tag(body: RenameBody, session: Session = Depends(get_session)) -> dict:
    """Rename a tag everywhere; renaming onto an existing tag merges them."""
    try:
        before = tags_repo.rename(session, [body.old], body.new)
        library = library_meta.retag_everywhere(session, [body.old], normalise_tags([body.new])[0])
    except ValueError as exc:
        # A blank new name: a plain 400, not a tag of "" on every note.
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    session.commit()
    return _answer(before, library, tags_repo.skipped(session), saved_words.follow(session, "tag", [body.old], normalise_tags([body.new])[0]))


@router.post("/merge")
def merge_tags(body: MergeBody, session: Session = Depends(get_session)) -> dict:
    """Fold several tags into one name (which may be new or already exist)."""
    try:
        before = tags_repo.rename(session, body.names, body.into)
        library = library_meta.retag_everywhere(session, body.names, normalise_tags([body.into])[0])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    session.commit()
    return _answer(before, library, tags_repo.skipped(session), saved_words.follow(session, "tag", body.names, normalise_tags([body.into])[0]))


@router.post("/delete")
def delete_tag(body: DeleteBody, session: Session = Depends(get_session)) -> dict:
    """Take a tag off every note that has it. The notes stay."""
    wanted = [t for t in [body.name, *body.names] if t.strip()]
    if not wanted:
        raise HTTPException(status_code=400, detail="Say which tag to remove.")
    before, library = tags_repo.remove(session, wanted), library_meta.retag_everywhere(session, wanted)
    session.commit()
    return _answer(before, library, tags_repo.skipped(session))


@router.post("/bulk")
def bulk_edit_tags(body: BulkBody, session: Session = Depends(get_session)) -> dict:
    """Add tags to, and remove tags from, the chosen notes in one go."""
    before = tags_repo.bulk_edit(session, body.ids, body.add, body.remove)
    session.commit()
    return _answer(before, skipped=tags_repo.skipped(session))


@router.post("/restore")
def restore_tags(body: RestoreBody, session: Session = Depends(get_session)) -> dict:
    """Put notes' tags back to the given lists: the undo of the writes above."""
    library_meta.restore_tags(session, body.library)
    before = tags_repo.restore(session, body.notes)
    session.commit()
    return _answer(before, skipped=tags_repo.skipped(session))


class FollowedQuery(BaseModel):
    list: Literal["saved_finds", "saved_searches"]
    name: str = Field(max_length=40)
    was: str = Field(max_length=saved_words.QUERY_CAP)
    now: str = Field(max_length=saved_words.QUERY_CAP)


class FollowedDocument(BaseModel):
    id: int
    revision_id: int
    wrote: str = Field(max_length=64)


class FollowedBody(BaseModel):
    """`queries` as a rename or a merge of a tag or a category answered it."""

    saved: list[FollowedQuery] = Field(default_factory=list, max_length=60)
    documents: list[FollowedDocument] = Field(default_factory=list, max_length=5000)


@router.post("/queries/restore")
def restore_queries(body: FollowedBody, session: Session = Depends(get_session)) -> dict:
    """The saved searches and query blocks that followed a rename, put back: its Undo. Answers its opposite, for Redo."""
    said = body.model_dump()
    return {"saved": [], "documents": []} | saved_words.restore(session, said["saved"], said["documents"])


#: How many turned-down tags the tag manager lists.
TURNED_DOWN_LISTED = 50


@router.get("/turned-down")
def list_turned_down(
    response: Response,
    limit: int = Query(default=TURNED_DOWN_LISTED, ge=1, le=1000),
    session: Session = Depends(get_session),
) -> list[dict]:
    """The tags turned down when offered, most often first, and whether that
    now makes them offered less (INBOX 781: learning from discards across
    notes, with a way back)."""
    from tessellate.ai import tagging

    rows = sorted(tagging.turned_down(session).values(), key=lambda row: (-row[1], row[0].casefold()))
    response.headers["X-Total-Count"] = str(len(rows))
    return [
        {"tag": tag, "notes": notes, "damped": notes >= tagging.TURNED_DOWN_OFTEN}
        for tag, notes in rows[:limit]
    ]


class OfferAgainBody(BaseModel):
    tag: str = Field(min_length=1, max_length=60)


@router.post("/turned-down/offer-again")
def offer_tag_again(body: OfferAgainBody, session: Session = Depends(get_session)) -> dict:
    """Forget the turn-downs so far: the tag is offered as before."""
    from tessellate.ai import tagging

    tagging.offer_again(session, body.tag)
    return {"ok": True}
