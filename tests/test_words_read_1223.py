"""L-general-3281, 3270, 2906: joined words kept, numbers found without their
comma, and "last october" read as a month."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from tessellate.search import query
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("word", ["standup", "signup", "catchup", "washup", "checkin", "handover"])
def test_a_joined_word_in_a_reminder_is_not_split(client, monkeypatch, word):
    pin_clock(monkeypatch, NOW)
    said = client.post("/reminders/parse", json={"text": f"{word} tomorrow at 9"}).json()
    assert said["text"].lower() == word, said


@pytest.mark.parametrize(("said", "month"), [("bread last october", 10), ("last march", 3)])
def test_last_month_names_are_a_window_of_writing(said, month):
    found = query.understand(said, NOW)
    assert (found.since, found.until.month) == (date(2026, month, 1), month), found


@pytest.mark.parametrize(("typed", "held"), [("18500", "$18,500"), ("18,500", "18500 dollars"), ("$1950", "$1,950")])
def test_find_anything_finds_a_number_with_or_without_its_comma(client, typed, held):
    client.post("/entries", json={"content": f"The car costs {held} this year."})
    found = client.get("/search", params={"q": typed}).json()
    assert "car costs" in str(found), found
