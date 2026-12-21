"""Read a picture's EXIF date taken and GPS position, locally, from its first bytes (L-general-727).

Pillow only; a file with no EXIF, a cut-off header or a format without it answers an empty `PhotoFacts`, never an error, because an upload must not fail over metadata nobody asked for.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import datetime

#: How much of the file is read: EXIF sits in the first segments of a JPEG, and a prefix keeps a 40 MB photo from being read twice.
PREFIX_BYTES = 1024 * 1024
_EXIF_IFD, _GPS_IFD = 0x8769, 0x8825
_ORIGINAL, _DIGITIZED, _MODIFIED = 36867, 36868, 306


@dataclass(frozen=True)
class PhotoFacts:
    date_taken: datetime | None = None
    lat: float | None = None
    lon: float | None = None


def _when(text: object) -> datetime | None:
    try:
        return datetime.strptime(str(text).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def _degrees(dms: object, ref: object) -> float | None:
    try:
        deg, minutes, seconds = (float(part) for part in dms)  # type: ignore[attr-defined]
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    value = deg + minutes / 60 + seconds / 3600
    return -value if str(ref).upper() in ("S", "W") else value


def read(data: bytes) -> PhotoFacts:
    """The date taken and position in these file bytes, or nothing."""
    try:
        from PIL import Image  # noqa: PLC0415  # only an upload pays for the import

        with Image.open(io.BytesIO(data)) as image:
            exif = image.getexif()
            inner = exif.get_ifd(_EXIF_IFD)
            gps = exif.get_ifd(_GPS_IFD)
    except Exception:  # noqa: BLE001  # a truncated or odd file is just a picture without facts
        return PhotoFacts()
    taken = _when(inner.get(_ORIGINAL) or inner.get(_DIGITIZED) or exif.get(_MODIFIED))
    lat, lon = _degrees(gps.get(2), gps.get(1)), _degrees(gps.get(4), gps.get(3))
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        lat = lon = None
    return PhotoFacts(taken, lat, lon)
