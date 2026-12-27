"""The "nearest" note shares the thing asked about, not only whose it is (L-general-4666)."""

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests._seed_composer_1212_realise import NOW
from tests.test_chat_quiz_route_l283 import _chat


def test_a_name_alone_is_not_near(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Jo's swimming lessons\nJo's swimming lessons are on Tuesdays at 5pm.")
    session.commit()
    said = _chat(client, "When does Jo's passport expire?")["text"]
    assert "swimming" not in said and "Jo's passport" in said, said


@pytest.mark.parametrize("asked", ["When does Jo's insurance end?", "When is Jo's birthday?", "When is Jo's exam?", "What day is Jo's party?"])
def test_a_day_of_something_else_of_theirs_is_no_answer(client, session, monkeypatch, asked):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Jo's swimming lessons\nJo's swimming lessons are on Tuesdays at 5pm.")
    session.commit()
    said = _chat(client, asked)["text"]
    assert "swimming" not in said and "Tuesday" not in said, said


def test_the_day_of_the_thing_asked_about_is_still_read(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Jo's swimming lessons\nJo's swimming lessons are on Tuesdays at 5pm.")
    session.commit()
    assert "Tuesdays" in _chat(client, "When are Jo's swimming lessons?")["text"]


@pytest.mark.parametrize(("asked", "said"), [
    ("when is the harbor deadline", "No note mentions harbor, so your notes give no deadline for it."),
    ("what's the deadline for the harbor project", "No note mentions harbor project, so your notes give no deadline for it."),
    ("what is the kitchen budget", "No note mentions kitchen, so your notes give no budget for it."),
])
def test_another_projects_day_is_not_given_for_one_no_note_names(client, session, monkeypatch, asked, said):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Orchard project\nDeadline: 9 February 2027\nBudget: 4,500 pounds")
    manager.create_entry(session, "Orchard call: Sam wants the deadline moved a week")
    session.commit()
    assert _chat(client, asked)["text"] == said


@pytest.mark.parametrize("asked", ["when is the orchard deadline", "when is the orchrd deadline", "when is the deadline", "what's the deadline for the orchard plan",
                                   "when is the next deadline", "when is my earliest deadline", "when is the final deadline"])
def test_the_deadline_a_note_names_is_given(client, session, monkeypatch, asked):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Orchard plan\nDeadline: 9 February 2027")
    session.commit()
    assert "9 February 2027" in _chat(client, asked)["text"]


def test_a_named_ones_day_is_said_to_be_in_no_note(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Oat milk and bread")
    session.commit()
    said = _chat(client, "when is Jo's birthday")["text"]
    assert said.startswith("There's nothing in your notes about Jo's birthday."), said
