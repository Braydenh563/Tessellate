"""Pictures with an EXIF date taken are rows on the Timeline, on the day they were taken (L-general-727).

A fifth source beside notes, documents, reminders and goals: kind `photo`, read from `MediaUpload` and `Attachment` where `date_taken` is set. Opt-in (a request that names no kinds does not get them) because a phone's whole camera roll would otherwise bury the notes. An attachment's id is sent negative so one number names a row across both tables.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from tessellate.core.database import Attachment, Entry, MediaUpload
from tessellate.core.media_gc import sealed_only


def _in_window(at: datetime, since, until, on, today_here: str) -> bool:  # noqa: ANN001
    day = at.date()
    if (since is not None and day < since.date()) or (until is not None and day > until.date()):
        return False
    return not on or (day.strftime("%m-%d") == on and day.isoformat() != today_here)


def candidates(session: Session, since, until, on, today_here: str) -> list[tuple]:  # noqa: ANN001
    """(taken, id, row) for each shown picture in the window; a note's private or binned file is left out."""
    shown = list(session.query(MediaUpload).filter(MediaUpload.date_taken.isnot(None), MediaUpload.board_only.is_(False)))
    files = session.execute(
        select(Attachment).join(Entry, Attachment.entry_id == Entry.id).where(
            Attachment.date_taken.isnot(None), Entry.is_deleted == False, Entry.is_private == False  # noqa: E712
        )
    ).scalars()
    rows = [(m.date_taken.replace(tzinfo=None), m.id, m) for m in shown] + [(a.date_taken.replace(tzinfo=None), -a.id, a) for a in files]
    return [row for row in rows if _in_window(row[0], since, until, on, today_here)]


def page(session: Session, kinds: tuple, marks: dict, limit: int, window: tuple) -> list[tuple]:
    """The photo source's next `limit + 1` rows, latest taken first, past its mark; none unless asked for."""
    if "photo" not in kinds:
        return []
    mark = marks.get("photo")
    kept = [r for r in candidates(session, *window) if mark is None or (r[0], r[1]) < mark]
    kept.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [r for r in kept[: limit + 1] if not (isinstance(r[2], MediaUpload) and sealed_only(session, r[2].filename))]


def density(session: Session, kinds: tuple, window: tuple, counts: dict) -> None:
    """One tick on each day a shown picture was taken in the window."""
    if "photo" not in kinds:
        return
    for taken, _id, _row in candidates(session, *window):
        counts[taken.date().isoformat()] = counts.get(taken.date().isoformat(), 0) + 1


def place(found: list, placed: list[dict], scale: str, bucket_start: Callable[[datetime, str], str]) -> None:
    for taken, row_id, row in found:
        is_media = isinstance(row, MediaUpload)
        name = row.original_name if is_media else row.filename
        has_place = row.gps_lat is not None and row.gps_lon is not None
        placed.append(
            {
                "id": row_id,
                "kind": "photo",
                "key": f"photo:{'m' if is_media else 'a'}{abs(row_id)}",
                "_at": taken,
                "at": taken.isoformat(),
                "bucket": bucket_start(taken, scale),
                "placed_by": "taken",
                "phrase": "",
                "written_at": row.created_at.isoformat(),
                "category": "",
                "tags": [],
                "parent_id": None,
                "pinned": False,
                "space": "",
                "words": 0,
                "links": 0,
                "preview": f"{row.gps_lat:.4f}, {row.gps_lon:.4f}" if has_place else "",
                "title": name,
                "done": False,
                "priority": None,
                "entry_id": None if is_media else row.entry_id,
                "all_day": False,
                "url": f"/media/{row.filename}" if is_media else f"/files/{row.id}",
                "rating": row.rating or 0,
                "flagged": bool(row.flagged),
            }
        )
