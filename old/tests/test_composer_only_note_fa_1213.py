"""The "only note" line agrees with the sources (the owner, 2026-12-13).

"That is the only note you have on it so far." sat over a footer that read
"Sources: 5 notes · 1 document". The line is said only when the answer read
one note; with several read nothing is said, because a count of the notes read
after a right answer read as a doubt of it (audit 1222). Fixed day.
"""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_digest

TODAY = date(2026, 10, 20)


def _view(i: int, title: str, body: str) -> dict:
    stamp = f"2026-10-1{i}T09:00:00"
    return {"id": i, "source_id": i, "title": title, "content": f"# {title}\n\n{body}", "tags": [], "category": "Journal", "created_at": stamp, "updated_at": stamp}


LIGHTHOUSE = _view(1, "Lighthouse", "The lighthouse tour is on Saturday at 10am. Bring a jacket.")
OTHERS = [_view(2, "Groceries", "Buy milk and bread."), _view(3, "Gym", "Leg day on Monday."), _view(4, "Books", "Reading Piranesi.")]
ONLY = ("only note", "just the one note")


@pytest.mark.parametrize("question", ["lighthouse", "what about the lighthouse", "tell me about the lighthouse"])
def test_several_notes_read_never_say_only_note(question):
    said = composer_digest.answer(question, [LIGHTHOUSE, *OTHERS], today=TODAY)["text"]
    assert "only note" not in said and "so far" not in said, said
    assert "10am" in said and "Of the notes I read" not in said, said


@pytest.mark.parametrize("question", ["what about the lighthouse", "tell me about the lighthouse"])
def test_one_note_read_still_says_so(question):
    said = composer_digest.answer(question, [LIGHTHOUSE], today=TODAY)["text"]
    assert any(w in said for w in ONLY), said
