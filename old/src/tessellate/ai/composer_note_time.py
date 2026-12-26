"""A title-less note's quoted name that says a relative time (L-general-744,
INBOX 1339).

A theme line quotes the first words of a note that has no title ("your uni
days this week are…"). Said on a later day that reads as now, so the line
names such a note by its day instead (`composer_frame.group_line`'s `by_day`).
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_frame
from tessellate.core.lazyre import lazy_compile

#: Words of when that are relative to the day a note was written.
_RELATIVE_TIME = lazy_compile(
    r"\b(?:today|tomorrow|yesterday|tonight|(?:this|next|last) (?:week|weekend|month|year|morning|afternoon|evening)|last night)\b", re.I)


def says_relative_time(note: dict) -> bool:
    """A quoted (title-less) name that carries a relative time."""
    name = composer_frame.name_of(note)
    return name.startswith("“") and bool(_RELATIVE_TIME.search(name))


def stale_ids(members, today: date) -> frozenset[int]:  # noqa: ANN001
    """The members written before `today` whose quoted name says a relative time."""
    return frozenset(v.id for v in members if v.written and v.written < today and says_relative_time(v.note))
