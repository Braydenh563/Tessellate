"""How sure the optical reader was of a reading (L-general-3346).

A page's regions keep the reader's own confidence (`PageRead.regions`), and the OCR workspace said it; the picture
viewer showed the same text with no word about it. Worked out here as `pageConfidence` (library-ocr-text.js) does, a
longer section counting for more, so the two places give one number.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from sqlalchemy.orm import Session

from tessellate.core import deps, ocr
from tessellate.repo import page_reads as page_reads_repo


def of(source: str, regions: Iterable[dict]) -> float | None:
    """0 to 100 for one page, or None when nothing says: a model's reading has no confidence, and words put right by
    hand are the person's, not the reader's."""
    regions = list(regions)
    if source != "tesseract" or any(r.get("original") is not None for r in regions):
        return None
    said = [(float(r.get("confidence") or 0), len(r.get("text") or "")) for r in regions]
    weight = sum(length for sure, length in said if sure)
    return round(sum(sure * length for sure, length in said) / weight, 1) if weight else None


def _of_blob(blob: str | None) -> float | None:
    try:
        stored = json.loads(blob or "{}")
        return of(stored.get("source") or "", stored.get("regions") or [])
    except (ValueError, TypeError, AttributeError):
        return None


def _by_page(session: Session, kind: str, source_id: int, *, looked: bool) -> dict[int, float]:
    """Page to sureness. `looked` counts a page the reader saw whoever's text is stored for it."""
    rows = page_reads_repo.for_source(session, kind, source_id)
    sure = {row.page: _of_blob(row.regions) for row in rows if looked or row.reader == "tesseract" or not (row.text or "").strip()}
    return {page: value for page, value in sure.items() if value is not None}


def by_kind(session: Session, kind: str, source_id: int, name: str) -> dict[tuple[str, int], float]:
    """(reading kind, page) to sureness for one file, "attachment" or "upload". A picture's optical reading is its one
    page; a document's is every page joined, which has no one number."""
    out = {("page", page): value for page, value in _by_page(session, kind, source_id, looked=False).items()}
    if Path(name).suffix.lower() in ocr.OCR_SUFFIXES:
        out |= {("ocr", page): value for page, value in _by_page(session, kind, source_id, looked=True).items()}
    return out


def stored(key: tuple[str, int]) -> dict[int, float]:
    """Page to sureness, for a caller with no session of its own (`_stored_range`)."""
    with deps.get_db().session() as session:
        return _by_page(session, *key, looked=False)
