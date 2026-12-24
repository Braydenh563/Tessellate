"""L-chat-1649: "show me smth cool" is answered with one thing from the notebook (an unexpected link, a forgotten
note, a note written on this day), never "Can you say a little more?". Model off. Fixed clock: 6 December 2026, 10:00.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from tessellate.core import clock
from tessellate.core.database import Entry, EntryLink
from tessellate.entry import manager
from tests._clock import pin_clock

NOW = datetime(2026, 12, 6, 10, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


def _ask(client, question):
    text = ""
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as r:
        for line in r.iter_lines():
            if line.strip():
                e = json.loads(line)
                if e["type"] == "answer":
                    text += e["delta"]
    return text


def _note(session, content, created):
    entry = manager.create_entry(session, content)
    session.commit()
    row = session.get(Entry, entry.id)
    row.created_at = created
    session.commit()
    return entry.id


def _pin(monkeypatch, moment):
    pin_clock(monkeypatch, moment)
    monkeypatch.setattr(clock, "today", lambda: moment.date())


@pytest.mark.parametrize("ask", ["show me smth cool", "show me something cool", "can you show me something interesting?", "give me something fun"])
def test_it_picks_something_instead_of_asking_what_to_say(client, session, ask):
    _note(session, "# Kettle\n\nDescale it in spring.", datetime(2026, 6, 1))
    text = _ask(client, ask)
    assert "Kettle" in text and "say a little more" not in text and "Cool how" not in text, text


def test_a_note_from_this_day_in_an_earlier_year_is_the_pick(client, session, monkeypatch):
    _note(session, "# Old trip\n\nLisbon.", datetime(2024, 12, 6, 9))
    _note(session, "# Kettle\n\nDescale it.", datetime(2026, 6, 1))
    _pin(monkeypatch, NOW)
    seen = {_ask(client, "show me something cool") for step in range(4) if not _pin(monkeypatch, NOW + timedelta(milliseconds=step))}
    assert any("On this day" in t and "Old trip" in t and "2 years ago" in t for t in seen), seen


def test_two_linked_notes_are_one_of_the_picks(client, session, monkeypatch):
    first = _note(session, "# Bread\n\nSourdough.", datetime(2026, 5, 1))
    second = _note(session, "# Starter\n\nFeed daily.", datetime(2026, 5, 2))
    session.add(EntryLink(source_entry_id=first, target_entry_id=second))
    session.commit()
    seen = {_ask(client, "show me something cool") for step in range(4) if not _pin(monkeypatch, NOW + timedelta(milliseconds=step))}
    assert any("Bread" in t and "Starter" in t and "linked" in t for t in seen), seen


def test_an_empty_notebook_says_so(client):
    assert "no notes" in _ask(client, "show me smth cool").lower()


def test_a_chip_for_a_title_that_says_note_does_not_double_the_word():
    from tessellate.ai import composer_suggest

    assert composer_suggest._the_note("Open", "Test table note") == "Open Test table note"
    assert composer_suggest._the_note("Open", "Dentist") == "Open the note about Dentist"
    asks = composer_suggest.reply("show me smth cool", ["Test table note"], seed="x")["asks"]
    assert "Open Test table note" in asks and not [a for a in asks if "note about Test table note" in a]
