"""A bare repeat with a chore verb ("every Sunday feed mossy", "feed mossy every Sunday") is a weekly reminder (L-chat-342)."""

from __future__ import annotations

import re

from tessellate.ai import recognise

_CHORE = r"(?:feed|water|take|call|clean|pay|walk|wash|empty|change|back up|check|buy|order|post|email|text|phone|tidy|mow|stretch|weigh|submit)"
_DAY = rf"(?P<day>{recognise.WEEKDAY_WORD.pattern}|day|morning|evening|night|weekday)"
_LEAD = re.compile(rf"^every\s+{_DAY}\s+(?P<act>{_CHORE}\b.+)$", re.I)
_TAIL = re.compile(rf"^(?P<act>{_CHORE}\b.+?)\s+every\s+{_DAY}$", re.I)


def match(said: str) -> re.Match | None:
    """The match carrying `day` and `act`, or None."""
    return _LEAD.match(said) or _TAIL.match(said)
