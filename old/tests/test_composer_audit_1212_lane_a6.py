"""Composer audit 2026-12-12, lane A6 (L-chat-610 to 616): questions asked of
the shared 1212 notebook whose answers fronted a deadline, listed the wrong
note, glued a title or pasted a note behind a lead-in. Fixed clock."""

from __future__ import annotations

from datetime import datetime

from tessellate.entry import manager
from tests._clock import pin_clock
from tests._seed_composer_1212 import NOW, seed
from tests.test_chat_quiz_route_l283 import _chat


def _ask(client, session, monkeypatch, question: str, *extra: tuple[str, str]) -> str:
    pin_clock(monkeypatch, NOW)
    seed(session)
    for made, content in extra:
        entry = manager.create_entry(session, content, "People", tags=["work"])
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()
    return _chat(client, question)["text"]


def test_a_deadline_stays_where_the_note_put_it(client, session, monkeypatch):
    """L-chat-610: "by Friday" is when the slides are due, not when it was said."""
    said = _ask(client, session, monkeypatch, "what did I tell Priya", ("2026-11-17T10:00", "I told Priya I would send the slides by Friday."))
    #: Read aloud: "You told Priya you would send the slides by Friday 20 November."
    assert "You told Priya you would send the slides by Friday 20 November." in said, said


def test_a_decision_asked_by_its_kind_is_read_from_the_notes(client, session, monkeypatch):
    """L-chat-611: "what did we decide about the database" is a notes question, not chat recall."""
    said = _ask(client, session, monkeypatch, "what did we decide about the database")
    assert "I found no earlier chat" not in said, said
    assert "MongoDB for the reporting service" in said, said


def test_a_meeting_decisions_are_read_from_its_note(client, session, monkeypatch):
    """L-chat-611: the project sync's decisions, not chat recall."""
    said = _ask(client, session, monkeypatch, "what did we decide in the project sync")
    assert "I found no earlier chat" not in said, said
    assert "Launch moves to 15 January" in said and "Export moves to January" in said, said


def test_how_much_of_a_lift_is_the_lift_not_money(client, session, monkeypatch):
    """L-chat-612: "how much did I deadlift" is a weight, never the goals' savings line."""
    said = _ask(client, session, monkeypatch, "how much did I deadlift")
    assert "$5,000" not in said and "Japan" not in said, said
    assert "110kg" in said, said


def test_flights_are_said_with_their_day_not_glued_to_a_title(client, session, monkeypatch):
    """L-chat-613: "Japan trip on Flights booked for 10 March." glued the note's label to its line."""
    said = _ask(client, session, monkeypatch, "when are my flights")
    assert "on Flights" not in said and "trip on" not in said, said
    assert "10 March" in said, said


def test_a_trip_booked_ahead_is_not_said_as_one_been_on(client, session, monkeypatch):
    """L-chat-613: "At the japan trip on 15 September you wrote ..., and you wrote ...": the trip is
    booked for March, its name keeps its capital and the note's words are quoted once."""
    said = _ask(client, session, monkeypatch, "how long is the Japan trip")
    assert "At the" not in said and "japan trip" not in said, said
    assert said.count("you wrote") <= 1, said
    assert "Tokyo 4 nights, Kyoto 3 nights" in said, said


def test_what_a_person_is_doing_reads_their_actions_as_actions(client, session, monkeypatch):
    """L-chat-614: "Lena: update the roadmap" is a task, so "what is Lena doing" is not "Lena is doing update"."""
    said = _ask(client, session, monkeypatch, "what is Lena doing")
    assert "is doing update" not in said
    assert "Lena is to update the roadmap and email the beta testers." in said


def test_how_should_i_do_a_skill_reads_the_note_not_help(client, session, monkeypatch):
    """L-chat-615: a social skills note answers "how should I do eye contact", not a Help answer about Logs."""
    said = _ask(client, session, monkeypatch, "how should I do eye contact")
    assert "Logs" not in said and "Show me Models" not in said
    assert "hold it for three seconds" in said


def test_what_did_i_choose_restates_the_changed_mind(client, session, monkeypatch):
    """L-chat-616: "what did I choose" restates the decision as "what did I decide" does, not a raw paste."""
    said = _ask(client, session, monkeypatch, "what did I choose for the reporting service")
    assert "Here is what you wrote" not in said and "Changed my mind:" not in said
    assert "Postgres" in said
