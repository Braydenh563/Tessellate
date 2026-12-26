"""A picture's date taken and position, and the owner's rating and flag, for the Library (L-general-727).

`PhotoFactsOut` is what both gallery shapes (`MediaUploadOut`, `AttachmentGalleryOut`) carry; `of` fills the five photo fields from a row and `stamp` reads them off the file on upload. The two mark routes are in `routes_files_readings.py`, so this module stays below `routes_files.py`.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from tessellate.core import photometa, sealed_files


class PhotoFactsOut(BaseModel):
    #: What it is filed under (`library_meta.shown`), as a note's card says.
    tags: list[str] = []
    category: str = ""
    properties: dict[str, str] = {}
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
