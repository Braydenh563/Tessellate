"""Four of w-lifetimes3's probe: what left me a thing or delivered it began my having it, and a plan is never "the last time"."""

from __future__ import annotations

import pytest

from tests.test_composer_frame_1110 import _ask


def _said(client, question, *notes):
    for text in notes:
        made = client.post("/entries", json={"content": text})
        assert made.status_code in (200, 201)
    return _ask(client, question, [])["text"]


@pytest.mark.parametrize("note, question", (
    ("Nan left me the piano.", "how long have I had the piano"),
    ("The new sofa was delivered.", "how long have I had the sofa"),
))
def test_it_began_then(client, note, question):
    said = _said(client, question, note)
    assert "do not say a duration" not in said and note.rstrip(".") in said, said


def test_a_plan_does_not_lead_the_last_time(client):
    said = _said(client, "when did I last see Ola", "Had coffee with Ola.", "Might see Ola on Friday.")
    assert said.index("Had coffee") < said.index("Might see"), said
