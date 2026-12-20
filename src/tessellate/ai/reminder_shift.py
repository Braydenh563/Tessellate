"""A reminder moved or snoozed is read against its own time (L-chat-946).

"snooze the rent reminder by a week" adds a week to when the reminder is due, not to now; "move the cake reminder to
monday" changes the day and keeps the time of day the reminder already had. A time said with its own clock ("monday at
3pm", "tomorrow morning", "in 2 hours") is taken as said.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

_DURATION = re.compile(r"^(?:an?|\d+|one|two|three|four|five|six|seven)\s+(?:minute|hour|day|week|month)s?$", re.I)
_CLOCKED = re.compile(r"\d\s*(?:am|pm|:)|\bnoon\b|\bmidnight\b|\bmidday\b|\bo'?clock\b|\b(?:morning|afternoon|evening|night|tonight|now)\b|\bin\s+(?:an?|\d+)\s+(?:minute|hour)s?\b|\b\d{1,2}\s*h\b", re.I)


def own_clock(stored: datetime) -> datetime:
    """A stored (UTC) due time as the wall time on the person's clock."""
    from tessellate.core import deps
    from tessellate.core.config import user_now

    zone = user_now(deps.get_config()).tzinfo
    return stored.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None) if stored.tzinfo is None else stored.astimezone(zone).replace(tzinfo=None)


def adjusted(parsed: dict, stored_due: datetime, due: datetime) -> datetime:
    """`due` (read against now) corrected against the reminder's own time: "by a week" adds to it, a bare day keeps its time of day."""
    from tessellate.ai import when

    said = str(parsed.get("said") or "").strip()
    own = own_clock(stored_due)
    if parsed.get("by") and _DURATION.match(said):
        return when.resolve("in " + said, own) or due
    if parsed.get("intent") == "reschedule" and said and not _CLOCKED.search(said):
        return due.replace(hour=own.hour, minute=own.minute, second=0, microsecond=0)
    return due
