"""What a picture or file knows about itself and what its owner marked on it (L-general-727).

One mixin on both upload tables (`MediaUpload`, `Attachment`), so the Library's Images and Files gallery reads the same five columns whichever table a card came from. `date_taken`, `gps_lat` and `gps_lon` are read from the picture's EXIF on upload (`core/photometa.py`) and are NULL for anything without them; `rating` (0 to 5) and `flagged` are the owner's own marks.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from tessellate.core.database_base import DateTime


class PhotoMarks:
    #: When the camera says the picture was taken (local wall time, no zone: EXIF has none).
    date_taken: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    gps_lat: Mapped[float | None] = mapped_column(Float, default=None)
    gps_lon: Mapped[float | None] = mapped_column(Float, default=None)
    rating: Mapped[int] = mapped_column(Integer, default=0)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
