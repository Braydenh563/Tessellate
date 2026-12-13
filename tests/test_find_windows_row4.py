"""Find anything row 4 (UI_MODERNISATION, the command palette and Find anything):
"last week" and "in March" are windows through the one reading (CHAT_PLAN
decision 47), and every result is dated inside the window.

The window is `search.query.understand`'s; each hit's `written` day is checked
against it, for the subject-and-window queries and the window-only ones, on
notes written across a year and a half (the fixed clock decides "today").
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.core import clock
from tessellate.search.query import understand

QUERIES = [
    "harbor last week", "harbor in March", "last week", "in March", "harbor yesterday", "harbor this month",
    "harbor two weeks ago", "harbor last month", "notes from last week", "what did I write in March",
    "harbor in the last two weeks", "harbor this year",
]


def _days_back(n: int) -> datetime:
    return datetime.combine(clock.today() - timedelta(days=n), datetime.min.time()).replace(hour=10)


@pytest.fixture
def dated(session):
    from tessellate.entry import manager

    today = clock.today()
    march = datetime(today.year if today.month > 3 else today.year - 1, 3, 12, 10)
    for when in [_days_back(0), _days_back(1), _days_back(4), _days_back(9), _days_back(15), _days_back(40), march, march.replace(year=march.year - 1), _days_back(200)]:
        entry = manager.create_entry(session, f"harbor survey notes, the {when:%d %B %Y} visit")
        entry.created_at = entry.updated_at = when
        session.commit()
    return session


@pytest.mark.parametrize("q", QUERIES)
def test_every_hit_is_dated_inside_the_window(dated, q):
    from tessellate.search import engine

    asked = understand(q, now=clock.today())
    assert asked.since is not None or asked.until is not None, f"{q!r} reads no window"
    hits = engine.search(dated, q, ctx=None)
    assert hits, f"{q!r} found nothing"
    for hit in hits:
        written = str(hit.written)[:10]
        assert written, hit
        assert (asked.since is None or written >= asked.since.isoformat()) and (asked.until is None or written <= asked.until.isoformat()), (q, written, asked.since, asked.until)
