"""\"List my X stuff\" keeps every note on the subject, however it is punctuated (hub review of w-chat25back)."""

import pytest

from tests import _ask_set, _owner_asks
from tests._clock import pin_clock

from tessellate.entry import manager


def _seed(session, *notes):
    for note in notes:
        manager.create_entry(session, note)
    session.commit()


@pytest.mark.parametrize("ask", [
    "list my workout stuff", "list my workout stuff?", "List my workout stuff.", "can you list my workout stuff",
    "list my workout stuff please",
])
def test_every_way_of_asking_makes_the_list(client, session, ask):
    _seed(session, "Workout: squats 3x8 and lunges.", "Workout on Monday was a 5k run.", "New workout idea: swim on Fridays.")
    said = _ask_set._ask(client, ask, [])["text"]
    assert "About “workout” you have 3 notes" in said.replace("three", "3"), said


@pytest.mark.parametrize("ask", ["list my accounting stuff", "everything about accounting"])
def test_the_notes_that_use_the_unit_code_are_listed_with_the_document(client, session, monkeypatch, ask):
    pin_clock(monkeypatch, _owner_asks.NOW)
    _seed(session, *_owner_asks.NOTES)
    client.post("/documents", json={"title": "Accounting summary", "content": "A summary of accounting."})
    said = _ask_set._ask(client, ask, [])["text"]
    assert "Accounting summary" in said and "ACC2100" in said, said
