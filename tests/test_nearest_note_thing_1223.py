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
