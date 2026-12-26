"""L-chat-2421: a note naming two sides is counted for both, so the lead says so and the counts add up."""

from __future__ import annotations

from tessellate.entry import manager
from tests.test_composer_short_answers_l2236 import _ask


def test_the_lead_says_a_shared_note_is_counted_twice(client, session):
    manager.create_entry(session, "Lisbon: the tram 28 is crowded, go early.")
    manager.create_entry(session, "Flights to Lisbon cost 120 on Friday.")
    session.commit()
    said = _ask(client, "what do I know about Lisbon and flights")
    assert "Two notes mention Lisbon and one mentions Flights. One note mentions both." in said, said


def test_three_subjects_say_more_than_one(client, session):
    manager.create_entry(session, "Lisbon: the tram 28 is crowded, go early.")
    manager.create_entry(session, "Flights to Lisbon cost 120 on Friday.")
    manager.create_entry(session, "Food: try pastel de nata.")
    session.commit()
    said = _ask(client, "what do I know about Lisbon and flights and food")
    assert "One note mentions more than one of them" in said, said


def test_no_overlap_says_nothing_about_it(client, session):
    manager.create_entry(session, "Lisbon: the tram 28 is crowded, go early.")
    manager.create_entry(session, "Food: try pastel de nata.")
    session.commit()
    said = _ask(client, "what do I know about Lisbon and food")
    assert "both" not in said.lower().split("**")[0], said
