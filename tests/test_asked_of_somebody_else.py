"""A question of somebody else's doing is not answered with the writer's own (L-chat-11500)."""

from __future__ import annotations

import pytest

from tests.test_composer_frame_1110 import _ask


def _said(client, question, *notes):
    for text in notes:
        made = client.post("/entries", json={"content": text})
        assert made.status_code in (200, 201)
    return _ask(client, question, [])["text"]


@pytest.mark.parametrize("question", (
    "when did my sister have surgery", "did my sister have surgery", "has my brother had surgery", "when did Beth have surgery",
))
def test_my_own_is_not_theirs(client, question):
    said = _said(client, question, "Had surgery today.", "My sister rang.", "My brother rang.", "Beth rang.")
    assert said.startswith("None of your notes that mention surgery speaks of"), said


@pytest.mark.parametrize("note", (
    "My sister had surgery today.", "My sister rang. She had surgery this morning.", "My sister's surgery went well.",
))
def test_a_note_of_theirs_answers(client, note):
    assert "None of your notes" not in _said(client, "did my sister have surgery", note)


def test_their_name_is_as_good_as_the_word(client):
    said = _said(client, "did my sister have surgery", "Mel is my sister.", "Mel had surgery today.")
    assert "None of your notes" not in said, said


def test_a_thing_no_note_holds_is_left_to_the_other_readers(client):
    assert "speaks of" not in _said(client, "did my sister have surgery", "Walked the dog.")
