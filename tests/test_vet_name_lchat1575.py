"""L-chat-1575: "what is the vet's name" is answered from the note about the vet, not from a note that
only holds the word "name". Fixed clock."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core import clock
from tests._clock import pin_clock
from tests.test_show_me_something_lchat1649 import _ask, _note

NOW = datetime(2026, 12, 20, 12, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.mark.parametrize("said", ["what is the vet's name", "what is the vets name"])
def test_the_vets_note_answers_not_one_that_only_says_name(client, session, said):
    _note(session, "# Vet\n\nDr Patel, Elm Street. Phone 555 0102.", datetime(2026, 6, 5))
    _note(session, "# Wifi\n\nThe wifi name is HomeNet and the password is kettle42.", datetime(2026, 5, 5))
    _note(session, "# Dentist\n\nDr Lee, name on the card is Lee Chen.", datetime(2026, 8, 5))
    answer = _ask(client, said)
    assert "Patel" in answer and "HomeNet" not in answer and "Lee Chen" not in answer


def test_a_named_thing_still_answers_for_its_own_name(client, session):
    _note(session, "# Wifi\n\nThe wifi name is HomeNet and the password is kettle42.", datetime(2026, 5, 5))
    _note(session, "# Vet\n\nDr Patel, Elm Street.", datetime(2026, 6, 5))
    assert "HomeNet" in _ask(client, "what is the wifi name")


def test_a_title_asked_for_is_said_and_never_left_empty(client, session):
    _note(session, "# Wifi\n\nThe network is HomeNet.", datetime(2026, 5, 5))
    assert "Wifi" in (said := _ask(client, "what is the title of my newest note")) and " is ." not in said, said
