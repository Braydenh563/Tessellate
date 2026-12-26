"""Notes that say the same things, found by their words: no search model, for a saved note and for one being written."""

from __future__ import annotations

import pytest

from tessellate.entry import link_wording

NOTES = {
    "third": "# Sourdough, third attempt\n75% hydration, 500 g strong white, 100 g starter. Better ear, still tight crumb.",
    "second": "# Sourdough, second attempt\n70% hydration. Overproofed overnight in the warm kitchen. Flat.",
    "ferry": "# Short story, the ferryman\nHe takes people over at night. One evening his daughter gets on and doesn't recognise him.",
    "ferry_day": "Ferryman: what does he do in the day? He mends nets he doesn't use.",
    "quote": "# Kitchen renovation quote\nMarek quoted £8,450 for the units and fitting.",
    "marek": "Ring the builder, ask Marek about the start date",
    "moved": "Garden: moved the rhubarb. Don't pick it the first year.",
    "pension": "Pension: moved 5% to 8%. HR says it starts with the January pay.",
    "wall": "Physio for the knee: split squats and wall sits, twice a week.",
    "paint": "Paint colours: leaning toward Pale Hound on the wall.",
}


@pytest.fixture
def book(client):
    ids = {key: client.post("/entries", json={"content": text}).json()["id"] for key, text in NOTES.items()}
    #: Enough others that a word two notes share is a rare one.
    for i in range(40):
        client.post("/entries", json={"content": f"Loose line {i}: nothing in it to go by, number {i * 7}"})
    return ids


def related(client, note_id):
    return [row["id"] for row in client.get(f"/entries/{note_id}/related").json()]


def test_similar_notes_are_found_with_no_search_model(client, book):
    rows = client.get(f"/entries/{book['second']}/related").json()
    assert [r["id"] for r in rows] == [book["third"]]
    assert "Both say" in rows[0]["link_reason"] or "both mention" in rows[0]["link_reason"].lower()


def test_what_both_are_headed_by_is_enough(client, book):
    assert related(client, book["ferry_day"]) == [book["ferry"]]


def test_a_name_joins_two_notes_even_first_in_its_sentence(client, book):
    assert related(client, book["marek"]) == [book["quote"]]


def test_an_everyday_word_in_common_joins_nothing(client, book):
    assert related(client, book["pension"]) == []
    assert related(client, book["wall"]) == []


def test_a_linked_note_is_not_offered_again(client, book):
    client.post(f"/entries/{book['second']}/links", json={"target_id": book["third"]})
    assert related(client, book["second"]) == []


def test_words_still_being_written_find_what_was_written_before(client, book):
    rows = client.post("/entries/close", json={"content": "Ferryman: maybe the daughter leaves the coin on the bench"}).json()
    assert [r["id"] for r in rows] == [book["ferry"], book["ferry_day"]]
    assert rows[0]["title"] == "Short story, the ferryman"
    assert "daughter" in rows[0]["snippet"]
    assert "“ferryman”" in rows[0]["reason"] or "“daughter”" in rows[0]["reason"]


def test_a_note_being_edited_is_not_offered_to_itself(client, book):
    rows = client.post("/entries/close", json={"content": NOTES["second"] + " Again.", "note_id": book["second"]}).json()
    assert [r["id"] for r in rows] == [book["third"]]


def test_writing_with_nothing_to_go_by_offers_nothing(client, book):
    for content in ("", "   ", "Hello", "the and of", '"" OR * NEAR(', "Lunch with somebody tomorrow"):
        assert client.post("/entries/close", json={"content": content}).json() == []


def test_a_note_in_the_bin_or_the_vault_is_never_offered(client, book):
    client.delete(f"/entries/{book['third']}")
    assert related(client, book["second"]) == []


def test_a_draft_is_not_offered_to_a_new_note(client, book):
    client.post("/entries", json={"content": "Quixotic zeppelins over Reykjavik", "is_draft": True})
    assert client.post("/entries/close", json={"content": "More on Quixotic zeppelins today"}).json() == []


def test_a_word_is_shown_as_it_was_written():
    assert link_wording.as_written("atla", "The Atlas plan") == "Atlas"
    assert link_wording.as_written("quote", "Two Quotes, then quotes") == "quotes"
    assert link_wording.as_written("replay", "It was replayed") == "replay"
