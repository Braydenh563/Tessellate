"""Where a snooze or a move lands, from the reminder's own time (L-chat-946)."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from tessellate.core.lazyre import lazy_compile

#: A time said with a clock, a part of the day or a length of hours or minutes; anything else is a day.
_CLOCKED = lazy_compile(r"\d\s*(?:am|pm|a\.m\.|p\.m\.)|\d:\d\d|\bat\s+\d|\b(?:noon|midday|midnight|morning|afternoon|evening|tonight|night|now|o'?clock|hours?|hrs?|minutes?|mins?)\b", re.IGNORECASE)


def day_only(said: str) -> bool:
    return not _CLOCKED.search(said)


def own_time(item_due: datetime, due: datetime, parsed: dict, now) -> datetime:  # noqa: ANN001
    """The wall time a snooze or move lands on: "by N" adds the length to the
    reminder's own time; a day said with no clock keeps its time of day;
    anything else is the time read (`due`)."""
    from tessellate.core import deps
    from tessellate.core.config import user_now

    zone = user_now(deps.get_config()).tzinfo
    own = item_due.replace(tzinfo=timezone.utc) if item_due.tzinfo is None else item_due
    own = own.astimezone(zone).replace(tzinfo=None)
    if parsed.get("by") and now is not None:
        return own + (due - now)
    if parsed.get("day_only") and parsed.get("said"):
        return datetime.combine(due.date(), own.time())
    return due
