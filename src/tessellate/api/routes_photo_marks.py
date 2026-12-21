"""A picture's date taken and position, and the owner's rating and flag, for the Library (L-general-727).

`PhotoFactsOut` is the five fields both gallery shapes (`MediaUploadOut`, `AttachmentGalleryOut`) carry; `of` fills them from a row and `stamp` reads them off the file on upload. The two mark routes live here so `routes_files.py` (at its size cap) does not grow.
"""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from tessellate.core import photometa, sealed_files
from tessellate.core.deps import get_session

router = APIRouter(tags=["files"])


class PhotoFactsOut(BaseModel):
    #: ISO-8601 local time from the EXIF, "" when the file has none (the never-null convention of the readings beside it).
    date_taken: str = ""
    gps_lat: float | None = None
    gps_lon: float | None = None
    rating: int = 0
    flagged: bool = False


class MarkBody(BaseModel):
    rating: int | None = Field(default=None, ge=0, le=5)
    flagged: bool | None = None


def of(row) -> dict:
    """The five fields of an upload or attachment row, as keyword arguments for its Out model."""
    return {
        "date_taken": row.date_taken.replace(tzinfo=None).isoformat() if row.date_taken else "",  # wall time: EXIF has no zone
        "gps_lat": row.gps_lat,
        "gps_lon": row.gps_lon,
        "rating": row.rating or 0,
        "flagged": bool(row.flagged),
    }


def stamp(row, path: Path) -> None:
    """Set the row's date taken and position from the stored file's first bytes; the caller commits."""
    try:
        facts = photometa.read(sealed_files.read_range(path, 0, photometa.PREFIX_BYTES - 1))
    except OSError:
        return
    row.date_taken, row.gps_lat, row.gps_lon = facts.date_taken, facts.lat, facts.lon


def _mark(row, body: MarkBody, session: Session) -> PhotoFactsOut:
    if body.rating is not None:
        row.rating = body.rating
    if body.flagged is not None:
        row.flagged = body.flagged
    session.commit()
    return PhotoFactsOut(**of(row))


@router.put("/media/{upload_id}/mark", response_model=PhotoFactsOut)
def mark_upload(upload_id: int, body: MarkBody, session: Session = Depends(get_session)) -> PhotoFactsOut:
    """Rate (0 to 5) and flag one Library upload."""
    from tessellate.api.routes_files import _existing_upload  # noqa: PLC0415  # that module includes the models above

    return _mark(_existing_upload(session, upload_id), body, session)


@router.put("/files/{attachment_id}/mark", response_model=PhotoFactsOut)
def mark_attachment(attachment_id: int, body: MarkBody, session: Session = Depends(get_session)) -> PhotoFactsOut:
    """Rate (0 to 5) and flag one note-attached file."""
    from tessellate.api.routes_files import _existing_attachment  # noqa: PLC0415

    return _mark(_existing_attachment(session, attachment_id), body, session)
