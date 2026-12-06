"""The Timeline's first page leads with the latest future row (L-timeline-14).

Owner report, 2026-12-05: the list view's top was a past week and reminders due
later could not be scrolled up to. This pins the data half: with a notebook of
past notes, a reminder a week ahead and one a month ahead, the feed's newest row
is the month-ahead reminder at every scale, so scrollTop 0 is the farthest
future. The paint half was measured in the browser at head 3d58ad6a and showed
the future weeks on top (`scratchpad/ui-sweeps/timeline-future.js`). Fixed
clock, so "a week" and "a month" ahead are the same days on every run.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.core import database
from tessellate.core.database import Entry
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _seed(client, session) -> str:
    for index in range(40):
        response = client.post("/entries", json={"content": f"Past note {index}"})
        assert response.status_code == 201
        entry = session.get(Entry, response.json()["id"])
        entry.created_at = database.utcnow() - timedelta(days=index + 1)
        session.commit()  # a pending write would lock the next request out
    for text, days in (("a week ahead", 7), ("a month ahead", 31)):
        due = (database.utcnow() + timedelta(days=days)).isoformat()
        made = client.post("/reminders", json={"text": text, "due_at": due})
        assert made.status_code in (200, 201)
    return (database.utcnow() + timedelta(days=31)).date().isoformat()


@pytest.mark.parametrize("scale", ["day", "week", "month"])
def test_the_newest_row_is_the_farthest_future_reminder(client, session, scale):
    farthest = _seed(client, session)
    body = client.get(f"/timeline?scale={scale}").json()
    first = body["rows"][0]
    assert first["kind"] == "reminder" and first["at"][:10] == farthest
    texts = [row.get("text") or row.get("title") for row in body["rows"][:2]]
    assert any("week ahead" in str(t) for t in texts), texts
