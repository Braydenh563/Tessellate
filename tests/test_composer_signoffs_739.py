"""L-chat-739: a sign-off or a filler is answered as one and never searched, read as a correction, or filled into an open slot."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns

#: Phrases that used to answer with the handicap again, a search for "not", or a note called "Never mind".
SIGNOFFS = ["got it", "no thanks", "wait", "hold on", "um", "lemme think", "dunno", "idk", "ok cool ty", "k thx", "ah ok"]


@pytest.mark.parametrize("said", SIGNOFFS)
def test_a_signoff_is_not_searched(client, session, monkeypatch, said):
    pin_clock(monkeypatch, NOW)
    seed(session)
    got = turns(client, "what is my handicap", said)[1]["text"]
    assert "handicap" not in got.lower() and "couldn't find" not in got and "did not catch" not in got, got
    assert "24" not in got, got


@pytest.mark.parametrize("first", ["new note", "remind me"])
@pytest.mark.parametrize("said", ["nvm", "never mind", "cancel", "cancel that"])
def test_a_signoff_drops_the_open_question(client, session, monkeypatch, first, said):
    pin_clock(monkeypatch, NOW)
    seed(session)
    got = turns(client, first, said)[1]["text"]
    assert got.startswith("Cleared."), got
