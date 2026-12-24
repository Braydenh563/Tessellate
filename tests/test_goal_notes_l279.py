"""Source text: the goal view's link controls are frontend JS in goals-view.js that pytest cannot run; the link card and its confirmation are run in Python.

L-chat-279: a goal and its steps link to notes. "link the Harbor report note to the Learn
Spanish goal" (or to a step of it) is a card that waits for Confirm, with Undo; the goal's
card lists its notes; "what notes are on the Learn Spanish goal" answers with no model.
Private and binned notes are never listed."""
from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts, goal_acts
from tessellate.entry import manager
from tessellate.repo import goal_notes, goals
from tests._clock import pin_clock
import tests._seed_r9_1109 as sd

NOW = datetime(2026, 12, 2, 9, 0)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _seed(session):
    goal = goals.create(session, "Learn Spanish", items=[{"text": "vocab"}, {"text": "verbs"}])
    note = manager.create_entry(session, "# Harbor report\n\nThe tide tables and the vocab list.")
    other = manager.create_entry(session, "# Dentist\n\nCheck-up on the 21st.")
    session.commit()
    return goal, note, other


def _do(session, sentence: str) -> dict:
    planned = acts.preview(session, acts.parse(sentence, NOW))
    if "card" not in planned:
        return planned
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    return {**planned, "done": done}


@pytest.mark.parametrize(("said", "parsed"), [
    ("link the Harbor report note to the Learn Spanish goal", {"intent": "goal_link", "note": "Harbor report", "goal": "Learn Spanish", "step": "", "on": True}),
    ("attach my Harbor report note to vocab on the Learn Spanish goal", {"intent": "goal_link", "note": "Harbor report", "goal": "Learn Spanish", "step": "vocab", "on": True}),
    ("unlink the Harbor report note from the Learn Spanish goal", {"intent": "goal_link", "note": "Harbor report", "goal": "Learn Spanish", "step": "", "on": False}),
])
def test_the_reader_takes_note_goal_and_step(said, parsed):
    assert goal_acts.read(said) == parsed, goal_acts.read(said)


@pytest.mark.parametrize("said", ["link the Harbor report note to the Dentist note", "link my notes together", "attach the file to the email"])
def test_a_sentence_without_the_word_goal_is_not_ours(said):
    assert goal_acts.read(said) is None


def test_link_waits_for_confirm_then_lists_on_the_card_and_undoes(session):
    goal, note, _ = _seed(session)
    planned = acts.preview(session, acts.parse("link the Harbor report note to the Learn Spanish goal", NOW))
    assert "card" in planned and "Harbor report" in planned["line"], planned
    assert goal_notes.notes_of(session, goal.id) == [], "nothing is written before Confirm"
    done = _do(session, "link the Harbor report note to the Learn Spanish goal")["done"]
    assert [n["id"] for n in goal_notes.notes_of(session, goal.id)] == [note.id]
    shaped = goals.page(session)["goals"][0]
    assert shaped["notes"] == [{"id": note.id, "title": "Harbor report", "item_id": None}], shaped
    acts.run(session, done["undo"])
    session.commit()
    assert goal_notes.notes_of(session, goal.id) == []


def test_a_note_can_hang_on_a_step_and_twice_is_said(session):
    goal, note, _ = _seed(session)
    _do(session, "link the Harbor report note to vocab on the Learn Spanish goal")
    got = goal_notes.notes_of(session, goal.id)
    assert got and got[0]["item_id"] == goals.items_of(session, goal.id)[0].id
    again = _do(session, "link the Harbor report note to vocab on the Learn Spanish goal")
    assert "card" not in again and "already" in again["line"], again


def test_the_unlink_sentence_removes_it(session):
    goal, _, _ = _seed(session)
    _do(session, "link the Harbor report note to the Learn Spanish goal")
    _do(session, "unlink the Harbor report note from the Learn Spanish goal")
    assert goal_notes.notes_of(session, goal.id) == []


def test_private_and_binned_notes_are_never_listed(session):
    goal, note, other = _seed(session)
    goal_notes.link(session, goal.id, note.id)
    goal_notes.link(session, goal.id, other.id)
    note.is_private = True
    other.deleted_at = datetime(2026, 12, 1)
    session.commit()
    assert goal_notes.notes_of(session, goal.id) == []


def test_deleting_the_goal_drops_its_links(session):
    goal, note, _ = _seed(session)
    goal_notes.link(session, goal.id, note.id)
    goals.delete(session, goal.id)
    session.commit()
    assert goal_notes.count(session) == 1  # in the bin it keeps them, for Restore (L-general-3330)
    goals.purge(session, goal)
    session.commit()
    assert goal_notes.count(session) == 0


def test_the_composer_answers_what_notes_are_on_a_goal(client, session):
    goal, note, _ = _seed(session)
    goal_notes.link(session, goal.id, note.id)
    session.commit()
    text = sd.ask(client, "what notes are on the Learn Spanish goal", notes_only=False, use_tools=False)["text"]
    assert "Harbor report" in text and f"#/notes/{note.id}" in text, text
    empty = sd.ask(client, "what notes are on the Learn Spanish goal", notes_only=False, use_tools=False)["text"]
    assert "Dentist" not in empty
    goals.create(session, "Run 5k")
    session.commit()
    none = sd.ask(client, "what notes are on the Run 5k goal", notes_only=False, use_tools=False)["text"]
    assert "no notes" in none.lower(), none


def test_the_goals_tab_draws_what_is_linked_as_chips_that_open_it():
    """The card shows `goal.linked`, notes and every other kind (L-general-5404), under the bar or the step."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "frontend/js/goals-view.js").read_text()
    row = src[src.index("function linkedRow("):src.index("const focusCard")]
    assert "goal.linked" in row and "openThing(link.kind, link.id)" in row and "makeUnlinkAccessible(off)" in row
    assert "...linkedRow(goal), list" in src and "...linkedRow(goal, item)" in src
