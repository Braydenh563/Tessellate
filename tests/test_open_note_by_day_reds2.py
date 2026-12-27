"""A title-less note is named "your note of <day>": its chip opens it, however `day_said` wrote the day. Read through
POST /chat/stream."""

from __future__ import annotations

import json
from datetime import date, datetime

import pytest

from tessellate.ai import recognise
from tessellate.core.calendar_words import day_said
from tessellate.core.database import Entry
from tests._clock import pin_clock

NOW = datetime(2026, 12, 27, 12)


@pytest.fixture()
def order():
    yield recognise.configure_date_order
    recognise.configure_date_order("auto")


@pytest.mark.parametrize("which", ["day", "month"])
@pytest.mark.parametrize("made", [datetime(2026, 12, 2, 12), datetime(2025, 12, 2, 12), datetime(2026, 12, 27, 9), datetime(2026, 12, 26, 9)])
def test_the_chip_opens_the_note(client, session, monkeypatch, order, which, made):
    pin_clock(monkeypatch, NOW)
    order(which)
    note_id = client.post("/entries", json={"content": "the boiler man is coming back about the valve and the pump"}).json()["id"]
    session.get(Entry, note_id).created_at = made
    session.commit()
    ago = (NOW.date() - made.date()).days
    day = {0: "today", 1: "yesterday"}.get(ago) or day_said(made.date(), date(2026, 12, 27))
    with client.stream("POST", "/chat/stream", json={"question": f"Open your note of {day}"}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    assert "found no" not in json.dumps(events) and str(note_id) in json.dumps([e for e in events if e["type"] != "meta"]), events
