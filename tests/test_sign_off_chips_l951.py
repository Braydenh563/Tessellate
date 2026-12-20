"""L-chat-951: a sign-off or a "whats up" offers no chips, whatever the last answer was about."""

import datetime as dt

import pytest

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.mark.parametrize("message", ["bye", "goodnight", "whats up"])
def test_a_sign_off_offers_no_chips_after_an_answer(client, session, monkeypatch, message):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 19, 9, 0))
    manager.create_entry(session, "# Mum\n\nMum's birthday is on 3 March.", "Family")
    session.commit()
    first = _chat(client, "when is mum's birthday")
    frame = (first.get("frame") or [{}])[-1].get("frame")
    said = _chat(client, message, [{"question": "when is mum's birthday", "answer": first["text"], "frame": frame}])
    assert not said.get("offer"), said["said"]


def test_thanks_still_offers_the_last_answer_its_chips(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 19, 9, 0))
    manager.create_entry(session, "# Mum\n\nMum's birthday is on 3 March.", "Family")
    session.commit()
    first = _chat(client, "when is mum's birthday")
    frame = (first.get("frame") or [{}])[-1].get("frame")
    said = _chat(client, "thanks", [{"question": "when is mum's birthday", "answer": first["text"], "frame": frame}])
    assert said.get("offer"), said["said"]
