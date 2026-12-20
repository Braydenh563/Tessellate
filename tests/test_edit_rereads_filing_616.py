"""L-general-616: an edit re-reads a note the notebook's words filed.

A note filed Work on "roster" and rewritten whole as a recipe stayed Work at
the same number, "filed by words", with no reason. The words are read again on
a content change: the same category takes its new number; another category is
not a silent move (the note may be open in the editor), it drops the note under
the review line, where the card's "check this" chip and the queue offer the
words' pick first. A filing the person made is never touched.
"""

from __future__ import annotations

from tessellate.entry import editing, manager
from tests.test_filing30 import FIXTURE

ROSTER = FIXTURE["notes"][1]["content"]
RECIPE = "Sourdough: 500g flour, 350g water, 10g salt. Bake at 230 for 40 minutes."


def _seeded(client) -> None:
    for note in FIXTURE["seeded"]:
        made = client.post("/entries", json={"content": note["content"], "category": note["category"]})
        assert made.status_code < 300


def _status(client, note_id: int) -> dict:
    return client.get(f"/entries/{note_id}/filing").json()


def test_a_rewritten_note_is_not_left_filed_on_words_it_lost(client):
    _seeded(client)
    made = client.post("/entries", json={"content": ROSTER}).json()
    before = _status(client, made["id"])
    assert (before["category"], before["filed_by"]) == ("Work", "words") and before["ai_confidence"] >= manager.REVIEW_CONFIDENCE
    edited = client.put(f"/entries/{made['id']}", json={"content": RECIPE})
    assert edited.status_code == 200
    after = _status(client, made["id"])
    assert after["category"] == "Work", "an edit never moves a note by itself"
    assert after["ai_confidence"] == editing.EDITED_AWAY_CONFIDENCE < manager.REVIEW_CONFIDENCE
    assert after["suggestions"][0] == "Cooking"
    assert "roster" not in (after["why"] + after["waits_why"]).lower()


def test_an_edit_that_keeps_the_subject_takes_the_new_number_and_an_edit_back_restores_it(client):
    _seeded(client)
    made = client.post("/entries", json={"content": ROSTER}).json()
    first = _status(client, made["id"])
    client.put(f"/entries/{made['id']}", json={"content": RECIPE})
    client.put(f"/entries/{made['id']}", json={"content": ROSTER})
    back = _status(client, made["id"])
    assert (back["category"], back["filed_by"], back["ai_confidence"]) == ("Work", "words", first["ai_confidence"])
    assert back["why"] == first["why"] and back["suggestions"] == []


def test_a_filing_the_person_made_is_never_reread(client):
    _seeded(client)
    made = client.post("/entries", json={"content": ROSTER, "category": "Work"}).json()
    client.put(f"/entries/{made['id']}", json={"content": RECIPE})
    after = _status(client, made["id"])
    assert (after["category"], after["filed_by"], after["ai_confidence"]) == ("Work", "user", 100)
