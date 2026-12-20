"""L-chat-945: 'change my handicap to 22' is an act on the note line that states it (model off, fixed clock)."""

from __future__ import annotations

import json

import pytest

from tests import _ask_set
from tests._clock import pin_clock


@pytest.fixture
def go(client, session, monkeypatch):
    from tessellate.entry import manager

    pin_clock(monkeypatch, _ask_set.NOW)
    for note in _ask_set.NOTES:
        manager.create_entry(session, note)
    session.commit()

    def ask(question):
        text, events = "", []
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
            for line in response.iter_lines():
                if line.strip():
                    event = json.loads(line)
                    events.append(event)
                    text += event.get("delta", "") if event.get("type") == "answer" else ""
        return text, next((e for e in events if e.get("type") == "act"), {})

    return ask


@pytest.mark.parametrize(
    ("question", "title", "was", "now"),
    [
        ("change my handicap to 22", "Golf", "My handicap is 24", "My handicap is 22"),
        ("update the wifi password to fig-kettle-9", "Wifi", "The wifi password is plumtree42", "The wifi password is fig-kettle-9"),
        ("change my rent to 340 a week", "Rent", "Rent is 320 a week", "Rent is 340 a week"),
    ],
)
def test_a_fact_edit_proposes_a_replace_card(go, question, title, was, now):
    text, act = go(question)
    step = act["steps"][0]
    assert step["name"] == "edit_note" and now in step["arguments"]["content"] and was not in step["arguments"]["content"], text
    assert title in act["items"] and "Confirm" in text


def test_a_fact_no_note_states_is_offered_as_a_new_note(go):
    text, act = go("update my shoe size to 11")
    assert act["steps"][0]["name"] == "create_note" and "shoe size" in act["steps"][0]["arguments"]["content"].lower(), text
    assert "no note" in text.lower()


@pytest.mark.parametrize("question", ["change the theme to dark", "set a reminder to call mum", "change my name to Sam"])
def test_other_acts_keep_their_readers(go, question):
    _, act = go(question)
    assert not act or act["steps"][0]["name"] not in {"edit_note"}
