"""A title-less note is opened by its day in every order with only one reading, whatever the date setting
(L-chat-11702: day first set, "open your note of December 2" found none)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import open_acts
from tessellate.ai.recognise_windows import configure_date_order
from tessellate.core.database import Entry
from tests._clock import pin_clock

@pytest.fixture(autouse=True)
def _order_back():
    yield
    configure_date_order(None)


WRITTEN = ["2 December", "December 2", "2nd December", "December 2nd", "the 2nd of December", "2 Dec", "Dec 2",
           "December 2, 2026", "2 December 2026", "Wednesday, December 2", "Wednesday 2 December", "Wed, 2nd Dec 2026",
           "2026-12-02"]


@pytest.mark.parametrize("order", ["day", "month"])
@pytest.mark.parametrize("said", WRITTEN)
def test_the_day_is_read_in_every_order(client, session, monkeypatch, order, said):
    pin_clock(monkeypatch, datetime(2026, 12, 27, 9))
    made = client.post("/entries", json={"content": "I had three lectures for my course"}).json()["id"]
    session.get(Entry, made).created_at = datetime(2026, 12, 2, 12)
    session.commit()
    configure_date_order(order)
    parsed = open_acts.read(f"open your note of {said}")
    assert parsed, said
    assert [r["id"] for r in open_acts.plan(session, parsed).get("open", [])] == [made]


@pytest.mark.parametrize("said", ["3 December", "2 December 2025", "December 12"])
def test_another_day_finds_nothing(client, session, monkeypatch, said):
    pin_clock(monkeypatch, datetime(2026, 12, 27, 9))
    made = client.post("/entries", json={"content": "I had three lectures for my course"}).json()["id"]
    session.get(Entry, made).created_at = datetime(2026, 12, 2, 12)
    session.commit()
    assert "open" not in open_acts.plan(session, open_acts.read(f"open your note of {said}"))
