"""The ranking panel is drawn from the very rows the words say, or not at all. Read through POST /chat/stream."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

import pytest

from tessellate.core.database import Entry
from tests._clock import pin_clock

NOW = datetime(2026, 12, 27, 12)
NOTES = [("rent", 90), ("rent", 91), ("rent", 92), ("subs", 1), ("subs", 2), ("food", 2), ("food,subs", 80), ("gym", 1)]


def _events(client, session, monkeypatch, question):
    pin_clock(monkeypatch, NOW)
    made = []
    for i, (tags, age) in enumerate(NOTES):
        body = client.post("/entries", json={"content": f"note {i} about things", "tags": tags.split(",")}).json()
        made.append((body["id"], age))
    for note_id, age in made:
        session.get(Entry, note_id).created_at = NOW - timedelta(days=age)
    session.commit()
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        return [json.loads(line) for line in response.iter_lines() if line]


@pytest.mark.parametrize("question", ["most used tags this week", "top tags this month", "which tag do I use most"])
def test_no_panel_contradicts_the_words(client, session, monkeypatch, question):
    events = _events(client, session, monkeypatch, question)
    assert not [e for e in events if e.get("panel") == "ranking"], events


@pytest.mark.parametrize("question", ["what are my most common tags", "top 2 tags"])
def test_the_panel_is_the_rows_the_words_say(client, session, monkeypatch, question):
    events = _events(client, session, monkeypatch, question)
    said = "".join(e.get("delta", "") for e in events if e["type"] == "answer")
    (panel,) = [e for e in events if e.get("panel") == "ranking"]
    named = re.findall(r"\[\*\*(\w+)\*\*\]\(#/notes\?tag=\w+\), (\d+) note", said)
    assert [(row["label"], str(row["count"])) for row in panel["rows"]] == named and named, said
