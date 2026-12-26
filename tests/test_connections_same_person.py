"""L-general-8513: a note's Connections lists the other notes naming the same person, with no model."""

from __future__ import annotations

from tessellate.entry import manager


def _note(session, text: str, **extra) -> int:
    entry = manager.create_entry(session, text, **extra)
    session.commit()
    return entry.id


def _same(client, note: int) -> dict[int, str]:
    return {row["id"]: row["reason"] for row in client.get(f"/entries/{note}/connections").json()["same_person"]}


def test_two_notes_about_one_person_are_joined_both_ways(client, session):
    birthday = _note(session, "Priya's birthday is 3 February. Likes ceramics.")
    coffee = _note(session, "Coffee with Priya on Tuesday, she wants to borrow the drill.")
    _note(session, "Shopping list: eggs, oat milk, coffee.")
    assert _same(client, birthday) == {coffee: "Also names Priya"}
    assert _same(client, coffee) == {birthday: "Also names Priya"}


def test_a_three_letter_name_counts(client, session):
    one = _note(session, "Had coffee with Sam. Sam says the boiler is loud.")
    two = _note(session, "Sam's new address is 4 Elm Road.")
    assert _same(client, one) == {two: "Also names Sam"}


def test_no_person_no_rows_and_a_word_inside_a_word_is_not_a_name(client, session):
    _note(session, "Samosa recipe: potato and peas.")
    plain = _note(session, "Shopping list: eggs, oat milk, coffee.")
    sam = _note(session, "Lunch with Sam on Friday.")
    assert _same(client, plain) == {}
    assert _same(client, sam) == {}


def test_a_linked_note_is_not_listed_twice(client, session):
    one = _note(session, "Coffee with Priya on Tuesday.")
    two = _note(session, "Priya likes ceramics.")
    linked = client.post(f"/entries/{one}/links", json={"target_id": two})
    assert linked.status_code < 300
    assert _same(client, one) == {}
