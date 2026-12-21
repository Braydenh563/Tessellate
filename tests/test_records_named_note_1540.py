"""L-chat-1540: 'From my shop prices note, what do the bicycle and the helmet cost?'
was taken by the records reader (table notes joined to money) and listed every
money note; a question that names a note is a search for that note."""

from datetime import datetime

from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

PRICES = """# Shop prices

Prices at the cycle shop:

| Item | Price |
| --- | ---: |
| Bicycle | 450 |
| Helmet | 35 |
| Lock | 22 |
"""


def test_a_named_note_is_searched_not_listed(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, datetime(2026, 12, 20, 10, 0))
    manager.create_entry(session, PRICES, "Money", [])
    manager.create_entry(session, "Dentist appointment cost 120 dollars on the King Street practice", "Health", [])
    said = _chat(client, "From my shop prices note, what do the bicycle and the helmet cost?")["text"]
    assert "Dentist" not in said and "dentist" not in said, said
    assert "newest first" not in said, said


def test_the_reader_leaves_a_named_note_and_keeps_its_own_asks():
    from datetime import date

    from tessellate.ai import composer_query, composer_records, composer_sources

    today = date(2026, 12, 20)
    sources = composer_sources.SOURCES

    def parsed(question):
        return composer_query._left_to_others(question, composer_records.parse(question, today, sources), sources[-1], ask=False)  # noqa: SLF001

    assert parsed("From my shop prices note, what do the bicycle and the helmet cost?")
    assert not parsed("list my 3 latest notes with their cost")
    assert not parsed("what was in the newest note, as a table")
