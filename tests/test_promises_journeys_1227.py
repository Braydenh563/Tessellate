"""Where a journey goes is no one a thing is owed to: "book the tram to Sintra" was a promise to Sintra."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import promises_read


def _to(text: str) -> list[str]:
    return [line.who for line in promises_read.read_note(text, datetime(2026, 10, 5)) if line.kind == "makes"]


@pytest.mark.parametrize("text", [
    "Need to book the tram to Sintra.", "I need to buy tickets to Porto.", "I need to get the bus to Leeds.",
    "I must check the train times and book a flight to Lisbon.", "I need to catch the last train to York",
])
def test_a_destination_is_owed_nothing(text):
    assert _to(text) == []


@pytest.mark.parametrize(("text", "who"), [
    ("I need to send the train tickets to Lena.", "Lena"), ("I need to give the tickets to Tom.", "Tom"), ("I need to book a table for Lena.", "Lena"),
    ("I need to buy train tickets for Priya.", "Priya"), ("I need to take the ticket stub to Tom.", "Tom"),
])
def test_a_person_still_is(text, who):
    assert _to(text) == [who]
