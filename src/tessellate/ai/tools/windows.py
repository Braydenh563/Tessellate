"""A date window for the listing tools: `since` and `until` on every lister (L-chat-381).

`_common._since_window` already reads `since` (a number of days, an ISO date, or
the user's words) into a stored start. This adds the other end: `until` is read
the same way and is **inclusive of the day it names** ("until 17 November" holds
everything made on the 17th), so "between 3 and 17 November" is one pair of
arguments. Bounds come back as naive UTC, the way the database stores them.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, or_

from tessellate.ai.tools._common import _since_window
from tessellate.core import config as cfg
from tessellate.core import deps


def _stored(at: datetime) -> datetime:
    return at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at


def _end_of(day: date, tz) -> datetime:  # noqa: ANN001
    return datetime.combine(day, time.max, tz)


def until_bound(value) -> datetime | None:  # noqa: ANN001
    """The stored instant an `until` value ends at, or None for no bound (or for
    words no calendar reading is found for: wider beats a wrong filter)."""
    text = " ".join(str(value or "").split())
    if not text:
        return None
    now = cfg.user_now(deps.get_config())
    if text.isdigit():
        return _stored(_end_of(now.date() - timedelta(days=int(text)), now.tzinfo))
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        from tessellate.ai import when as when_words

        found = when_words.span(text, now.date(), "past")
        return _stored(_end_of(found[1], now.tzinfo)) if found else None
    if when.tzinfo is None and len(text) <= 10:
        return _stored(_end_of(when.date(), now.tzinfo))
    return _stored(when if when.tzinfo else when.replace(tzinfo=now.tzinfo))


def bounds(since, until) -> tuple[datetime | None, datetime | None]:  # noqa: ANN001
    """(low, high) stored instants for a `since` and an `until`; either may be None."""
    low = high = None
    window = _since_window(since)
    if window is not None:
        low, high = window
    end = until_bound(until)
    if end is not None and (high is None or end < high):
        high = end
    return low, high


def said(since, until) -> str:  # noqa: ANN001
    """The window in words for a label: "since 3 Nov, until 17 Nov"."""
    return ", ".join(part for part in (f"since {since}" if since else "", f"until {until}" if until else "") if part)


def clause(since, until, columns: tuple):  # noqa: ANN001, ANN201
    """The where-clause: any of `columns` inside the window, or None for no window."""
    low, high = bounds(since, until)
    if low is None and high is None:
        return None
    return or_(*(and_(*([col >= low] if low else []), *([col <= high] if high else [])) for col in columns))


def inside(stamps, since, until) -> bool:  # noqa: ANN001
    """Whether any of these datetimes (naive or aware) falls in the window."""
    low, high = bounds(since, until)
    for at in stamps:
        if at is None:
            continue
        at = at.astimezone(timezone.utc).replace(tzinfo=None) if at.tzinfo else at
        if (low is None or at >= low) and (high is None or at <= high):
            return True
    return False


AUDIO_SUFFIXES = (".mp3", ".wav", ".m4a", ".ogg", ".oga", ".opus", ".flac", ".aac", ".webm")


def file_kind(row) -> str:  # noqa: ANN001
    """`image`, `audio` or `file`: what an upload or an attachment is, by its mime or its name."""
    mime = (getattr(row, "mime", None) or "").lower()
    name = (getattr(row, "original_name", None) or getattr(row, "filename", "") or "").lower()
    if mime.startswith("audio/") or name.endswith(AUDIO_SUFFIXES):
        return "audio"
    if mime.startswith("image/") or (not mime and hasattr(row, "original_name")):
        return "image"
    return "file"
