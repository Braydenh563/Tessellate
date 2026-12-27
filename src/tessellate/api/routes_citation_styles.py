"""The citation styles a person added: list, read one, add a .csl file, remove.

The built-in styles are `core/citations.py`'s; these are run by the page (`documents-cite-styles.js`), so the
server only keeps the file and says which documents ask for it. A download of a document in such a style is
therefore asked for with the wording the page worked out (the POST beside each export); a plain GET, with no page
behind it, leaves the marks and source lines as written, never another style's wording.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api.routes_documents import _existing, bundle_file, markdown_file, text_file
from tessellate.core import citation_styles, citations, docrefs
from tessellate.core.database import CitationStyle
from tessellate.core.deps import get_session
from tessellate.repo import citation_styles as styles

router = APIRouter(tags=["citation-styles"])


class StyleFile(BaseModel):
    csl: str


#: One citation, entry or note is a line or two; a long document has some hundreds.
Line = Annotated[str, Field(max_length=4000)]


class Wording(BaseModel):
    """What the page made of a document in an added style. `source` is the text it was worked out from."""

    source: str = Field(max_length=4_000_000)
    marks: list[tuple[int, int, Line]] = Field(max_length=5000)
    entries: list[Line] = Field(max_length=2000)
    heading: str = Field(default="", max_length=200)
    notes: list[Line] = Field(default_factory=list, max_length=5000)
    #: One list of entries for each `[Bibliography: a, b]` line, in order.
    lists: list[Annotated[list[Line], Field(max_length=2000)]] = Field(default_factory=list, max_length=200)


_FILES = {"md": markdown_file, "txt": text_file, "zip": bundle_file}


def _out(row: CitationStyle) -> dict:
    return {"slug": row.slug, "title": row.title, "note": citation_styles.read(row.csl)[1]}


def _row_or_404(db: Session, slug: str) -> CitationStyle:
    row = styles.by_slug(db, slug)
    if row is None:
        raise HTTPException(status_code=404, detail="That citation style is not in this notebook.")
    return row


@router.get("/citation-styles")
def list_styles(db: Session = Depends(get_session)) -> list[dict]:
    return [_out(row) for row in styles.every(db)]


@router.get("/citation-styles/{slug}")
def one_style(slug: str, db: Session = Depends(get_session)) -> dict:
    row = _row_or_404(db, slug)
    return {**_out(row), "csl": row.csl, "used_by": styles.used_by(db, slug)}


@router.post("/citation-styles")
def add_style(body: StyleFile, db: Session = Depends(get_session)) -> dict:
    title, note = citation_styles.read(body.csl)
    row, already = styles.add(db, title, body.csl)
    db.commit()
    return {"slug": row.slug, "title": row.title, "note": note, "already": already}


@router.delete("/citation-styles/{slug}", status_code=204)
def remove_style(slug: str, db: Session = Depends(get_session)) -> Response:
    styles.remove(db, _row_or_404(db, slug))
    db.commit()
    return Response(status_code=204)


@router.post("/documents/{document_id}/export.{kind}")
def worded_export(document_id: int, kind: Literal["md", "txt", "zip"], body: Wording, db: Session = Depends(get_session)) -> Response:
    """The same file as the GET beside it, with the page's wording put in. Writes nothing."""
    document = _existing(db, document_id)
    if body.source != (document.content or ""):
        raise HTTPException(status_code=409, detail="The document changed. Try the download again.")
    try:
        shown = citations.worded(body.source, body.marks, body.entries, body.heading, body.notes)
    except ValueError:
        raise HTTPException(status_code=422, detail="The citation wording does not match the document.") from None
    return _FILES[kind](document, shown and docrefs.with_lists(shown, body.lists))
