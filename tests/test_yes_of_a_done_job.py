"""A doing a note says as done is a yes: "fixed" answers "fix", and a particle is no part of the thing."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_stem import _stem
from tests.test_composer_frame_1110 import _ask


@pytest.mark.parametrize("past, verb", (("fixed", "fix"), ("mixed", "mix"), ("boxed", "box"), ("taxed", "tax"), ("waxed", "wax")))
def test_an_x_verb_folds_with_its_past(past, verb):
    assert _stem(past) == _stem(verb)


@pytest.mark.parametrize("note, question", (
    ("Fixed the leaking tap in the bathroom.", "did I fix the tap"),
    ("Picked up my new glasses.", "did I pick up my glasses"),
    ("Dropped off the parcel.", "did I drop off the parcel"),
))
def test_it_was_done(client, note, question):
    made = client.post("/entries", json={"content": note})
    assert made.status_code in (200, 201)
    assert _ask(client, question, [])["text"].startswith("Yes"), question
