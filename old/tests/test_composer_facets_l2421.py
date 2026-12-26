"""L-chat-2421: under three sides, a note counted for a side is listed under that side."""

from __future__ import annotations

from tessellate.entry import manager
from tests.test_composer_short_answers_l2236 import _ask


def _section(said: str, name: str) -> str:
    return said.split(f"\n**{name}**\n", 1)[1].split("\n\n", 1)[0]


def test_the_lead_count_matches_the_notes_under_each_heading(client, session):
    for text in (
        "# Lisbon trip\n\nLisbon flights booked for 12 November. Staying near Alfama.",
        "# Food\n\nTry pasteis de nata in Lisbon. Food tour on Friday.",
        "# Flights\n\nFlights out on Tuesday morning, window seat.",
    ):
        manager.create_entry(session, text)
    session.commit()
    said = _ask(client, "what do I know about Lisbon and flights and food")
    assert said.startswith("Two notes mention Lisbon"), said
    assert "pasteis" in _section(said, "Lisbon"), said
    assert "pasteis" not in _section(said, "Food") and "Food tour" in _section(said, "Food"), said
