"""L-world-class-948: a meeting saved with no title was named "Meeting", so several
became indistinguishable; it is named by its date, as a recording is."""

from __future__ import annotations

import pytest

from tests._clock import SUITE_LOCAL, SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """The no-date case reads the person's clock, pinned."""
    pin_clock(monkeypatch, SUITE_NOW)


def test_an_untitled_meeting_is_named_by_its_date(client) -> None:
    made = client.post("/meetings", json={"title": "  ", "when": "2026-10-07T14:00", "category": "Work"}).json()
    assert made["title"] == "Meeting 2026-10-07 14:00"


def test_an_untitled_undated_meeting_is_named_by_today(client) -> None:
    made = client.post("/meetings", json={"category": "Work"}).json()
    assert made["title"] == f"Meeting {SUITE_LOCAL:%Y-%m-%d %H:%M}"
    # Only the name: the note's own date stays empty, so it sits where it was written.
    assert made["properties"].get("date") in (None, [], [""])


def test_a_title_given_is_kept(client) -> None:
    made = client.post("/meetings", json={"title": "Weekly sync", "category": "Work"}).json()
    assert made["title"] == "Weekly sync"
