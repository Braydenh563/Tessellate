"""A thing a note holds is the person's own in either spelling: "my license" is the licence in the note, not the app's."""

from __future__ import annotations

import pytest

from tests.test_composer_frame_1110 import _ask


@pytest.mark.parametrize("question", ("where is my license", "where is my driving license", "my licence"))
def test_the_note_answers(client, question):
    made = client.post("/entries", json={"content": "My driving licence is in the blue folder."})
    assert made.status_code in (200, 201)
    assert "blue folder" in _ask(client, question, [])["text"], question
