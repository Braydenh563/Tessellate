"""What the third review of w-lifetimes3 found: the asked doing is never its own "not done", a verb that opens a
sentence is no name, and an irregular past counts as the doing done."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests.test_chat_reads_what_notes_show import _note
from tests.test_composer_frame_1110 import _ask


def _said(client, question, *notes):
    for text in notes:
        made = client.post("/entries", json={"content": text})
        assert made.status_code in (200, 201)
    return _ask(client, question, [])["text"]


@pytest.mark.parametrize("note, question", (
    ("Cancelled the gym membership today.", "when did I cancel the gym membership"),
    ("Cancelled the milk today.", "when did I last cancel the milk"),
    ("Travelled to Leeds today.", "when did I travel to Leeds"),
    ("Quit smoking today.", "when did I last smoke"),
    ("Stopped smoking today.", "when did I last smoke"),
    ("Finished painting the fence.", "when did I last paint the fence"),
    ("Went swimming today.", "when did I last swim"),
))
def test_the_doing_is_read_as_my_own_and_done(client, note, question):
    said = _said(client, question, note)
    assert "do not say" not in said and "somebody else" not in said, said


@pytest.mark.parametrize("done, undone, question", (
    ("Ran 5k this morning.", "Didn't run today, knee hurts.", "how long have I been running"),
    ("Swam ten lengths today.", "Didn't swim today.", "how long have I been swimming"),
    ("Sang with the choir.", "Didn't sing today.", "how long have I been singing"),
))
def test_an_irregular_past_is_the_doing_done(client, done, undone, question):
    said = _said(client, question, done, undone)
    assert "do not say that this has happened" not in said, said


def test_a_decision_not_to_is_still_not_done(client):
    said = _said(client, "when did I cancel the gym membership", "Decided not to cancel the gym membership.")
    assert "do not say that this has happened" in said, said


def test_a_name_that_is_also_a_past_still_owns_its_move(client):
    said = _said(client, "when did we move house", "Rose moved house today.")
    assert "do not say" in said, said


@pytest.mark.parametrize("state", ({"archived_at": datetime(2026, 1, 2)}, {"is_draft": True}), ids=("archived", "draft"))
def test_the_day_is_not_read_from_a_note_notes_does_not_list(client, session, state):
    _note(client, session, "Got the rabbit today.", **state)
    said = _ask(client, "when did I get the rabbit", [])["text"]
    assert "rabbit today" not in said, said
