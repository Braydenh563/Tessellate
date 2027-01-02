"""Correcting what a reader wrote, a section or a page at a time.

A word fixed in the OCR workspace used to live only on the screen it was typed
on. Here it becomes the stored reading: the section keeps its box and its
words, remembers what the reader had written (`original`, so it can be put
back), and the file's own text, which search and the notes read, says the same.

Its own module because routes_files_ocr.py is past its size cap (the reading
language's one route came along for the same reason); the helpers it shares are
reached there and through `rf`, as the readings routes do.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import routes_files as rf
from tessellate.api import routes_files_ocr as reading
from tessellate.api.routes_files_ocr import OcrRegionOut, OcrRegionsOut
from tessellate.core import ocr
from tessellate.core.database import Attachment, MediaUpload, utcnow
from tessellate.core.deps import get_session
from tessellate.repo import page_reads as page_reads_repo

router = APIRouter(tags=["files"])


class OcrSectionText(BaseModel):
    index: int = Field(ge=0)
    text: str = Field(max_length=100_000)


class OcrCorrectionBody(BaseModel):
    page: int = Field(default=0, ge=0)
    #: The sections that changed, by their number on the page.
    sections: list[OcrSectionText] = Field(default=[], max_length=2_000)
    #: Or the whole page at once, for a reading that has no sections (a vision
    #: model's page) and for a page typed by hand. Wins over `sections`.
    text: str | None = Field(default=None, max_length=400_000)
    #: Or the page as it was, sections and boxes, for Undo: typing over the
    #: whole of a boxed page drops its places on the picture, and only the
    #: reading itself can bring them back. Wins over both.
    was: OcrRegionsOut | None = None


def _is_pdf(row: MediaUpload | Attachment) -> bool:
    return row.filename.lower().endswith(".pdf")


def _set_text(session: Session, row, key: tuple[str, int], page: int, text: str, vision: bool) -> None:  # noqa: ANN001
    """Write the page's words where the rest of the app reads them."""
    if _is_pdf(row):
        kept = page_reads_repo.find_or_add(session, *key, page)
        if not (kept.text or "").strip() and not (kept.regions or "").strip():
            kept.reader = "typed"
        kept.text = text
    elif vision:
        row.vision_ocr_text = text or None
    else:
        row.ocr_text = text or None


def _stored_text(session: Session, row, key: tuple[str, int], page: int, vision: bool) -> str:  # noqa: ANN001
    if _is_pdf(row):
        kept = page_reads_repo.find(session, *key, page)
        return ((kept.text if kept else "") or "").strip()
    return ((row.vision_ocr_text if vision else row.ocr_text) or "").strip()


def _store_regions(session: Session, key: tuple[str, int], page: int, out: OcrRegionsOut | None) -> None:
    kept = page_reads_repo.find_or_add(session, *key, page)
    kept.regions = json.dumps(out.model_dump(exclude={"pages", "page", "readings"})) if out else ""


def _correct_sections(shown: OcrRegionsOut, sections: list[OcrSectionText]) -> None:
    """The new words in place, each section remembering the reader's own."""
    by_index = {region.index: region for region in shown.regions}
    if any(section.index not in by_index for section in sections):
        raise HTTPException(status_code=409, detail="This page was read again since. Open it again to correct it.")
    for section in sections:
        region = by_index[section.index]
        read = region.text if region.original is None else region.original
        region.text = section.text.strip()
        region.original = None if region.text == read.strip() else read


def _is_vision(row, shown: OcrRegionsOut | None) -> bool:  # noqa: ANN001
    """Whose reading is being corrected: a model's, or Tesseract's own."""
    if shown is None:
        return _is_pdf(row) or bool(row.vision_ocr_text)
    return shown.source == "edited-vision"


def _sections_of(text: str) -> list[OcrRegionOut]:
    return [OcrRegionOut(**block) for block in ocr.regions_from_reading(text)]


def _correct_page(shown: OcrRegionsOut | None, text: str, stored: str, field: str) -> OcrRegionsOut:
    """The whole page's text at once: its boxes go, and the reader's words are kept beside it."""
    read = (shown.original if shown else "") or stored
    edited = bool(text) and text != read
    return OcrRegionsOut(
        width=0,
        height=0,
        regions=_sections_of(text),
        source=f"edited-{field}" if edited else "reading",
        original=read if edited else "",
    )


def _correct_some(
    shown: OcrRegionsOut | None, sections: list[OcrSectionText], stored: str, field: str
) -> OcrRegionsOut:
    """The sections that changed. Ones split from a stored reading are never
    stored themselves: split it the same way, so the numbers mean the same thing."""
    out = shown or OcrRegionsOut(width=0, height=0, regions=_sections_of(stored), source="reading")
    _correct_sections(out, sections)
    if out.source != "tesseract":
        out.source = f"edited-{field}" if any(r.original is not None for r in out.regions) else "reading"
    return out


def _corrected(
    shown: OcrRegionsOut | None, body: OcrCorrectionBody, stored: str, field: str
) -> tuple[OcrRegionsOut, str]:
    """What the page's reading becomes, and its words as one text."""
    if body.text is not None and body.was is None:
        text = body.text.strip()
        return _correct_page(shown, text, stored, field), text
    out = body.was or _correct_some(shown, body.sections, stored, field)
    return out, "\n\n".join(r.text for r in out.regions if r.text)


def _correct(session: Session, row, key: tuple[str, int], body: OcrCorrectionBody) -> OcrRegionsOut:  # noqa: ANN001
    page = body.page if _is_pdf(row) else 0
    shown = reading._stored_regions(key, page)
    #: Tesseract's page corrected in place stays "tesseract", boxes and all; every other shape says who was corrected.
    vision = not (shown and shown.source == "tesseract") and _is_vision(row, shown)
    field = "vision" if vision else "tesseract"
    stored = _stored_text(session, row, key, page, vision)
    out, text = _corrected(shown, body, stored, field)
    _set_text(session, row, key, page, text, vision)
    row.text_set_at = utcnow()
    #: Back to the reader's own words: nothing of ours is left to keep.
    _store_regions(session, key, page, None if out.source == "reading" else out)

    session.flush()
    rf._reindex_file(session, *key)
    session.commit()
    out.page = page
    return out


@router.put("/media/{upload_id}/ocr-correction", response_model=OcrRegionsOut)
def correct_media_reading(
    upload_id: int, body: OcrCorrectionBody, session: Session = Depends(get_session)
) -> OcrRegionsOut:
    """Keep a correction to an upload's reading."""
    return _correct(session, rf._existing_upload(session, upload_id), ("upload", upload_id), body)


@router.put("/files/{attachment_id}/ocr-correction", response_model=OcrRegionsOut)
def correct_attachment_reading(
    attachment_id: int, body: OcrCorrectionBody, session: Session = Depends(get_session)
) -> OcrRegionsOut:
    """Keep a correction to a note's own file's reading."""
    return _correct(session, rf._existing_attachment(session, attachment_id), ("attachment", attachment_id), body)


class OcrLanguageBody(BaseModel):
    #: A Tesseract language code (`eng`, `deu`, `eng+deu`), or "" for the
    #: engine's default.
    language: str = Field(default="", max_length=80)


@router.post("/ocr/language")
def set_ocr_language(body: OcrLanguageBody) -> dict:
    """Remember which language Tesseract reads in. One setting for every read
    (see `ocr.LANGUAGE_PREFERENCE`); the answer is the engine status, so the
    caller repaints from the truth rather than from what it sent."""
    try:
        ocr.set_language(body.language)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ocr.engine_status()


class OcrEngineBody(BaseModel):
    #: "" for RapidOCR when it is here, or "tesseract".
    engine: str = Field(default="", max_length=20)


@router.post("/ocr/engine")
def set_ocr_engine(body: OcrEngineBody) -> dict:
    """Remember which local engine reads when nothing names one
    (`ocr.ENGINE_PREFERENCE`); answers with the engine status, as
    `/ocr/language` does."""
    try:
        ocr.set_engine(body.engine)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ocr.engine_status()
