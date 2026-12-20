"""L-chat-764: "the note about chess" names a note; it is never the note the answer before cited."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns


@pytest.mark.parametrize(("said", "names"), [
    ("bin the note about chess", "Chess club"),
    ("delete the note about chess", "Chess club"),
    ("pin the note called chess club", "Chess club"),
    ("summarise the note about sleep", "slept 7 hours"),
])
def test_a_named_note_replaces_the_carried_one(client, session, monkeypatch, said, names):
    pin_clock(monkeypatch, NOW)
    seed(session)
    got = turns(client, "show me the golf lesson note", "unpin it", said)[-1]["text"]
    assert names.lower() in got.lower() and "golf" not in got.lower(), got


def test_the_note_alone_is_still_the_carried_one(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    seed(session)
    got = turns(client, "show me the gym routine note", "delete the note")[-1]["text"]
    assert "Gym routine" in got, got
