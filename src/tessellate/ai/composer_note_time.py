"""A title-less note's quoted name that says a relative time (L-general-744,
INBOX 1339).

A theme line quotes the first words of a note that has no title ("your uni
days this week are…"). Said on a later day that reads as now, so the line
names such a note by its first words without them and its day (`composer_frame.group_line`'s `by_day`).
"""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_frame

def says_relative_time(note: dict) -> bool:
    """A quoted (title-less) name that carries a relative time."""
    name = composer_frame.name_of(note)
    return name.startswith("“") and bool(composer_frame.RELATIVE_TIME.search(name))


def stale_ids(members, today: date) -> frozenset[int]:  # noqa: ANN001
    """The members written before `today` whose quoted name says a relative time."""
    return frozenset(v.id for v in members if v.written and v.written < today and says_relative_time(v.note))
