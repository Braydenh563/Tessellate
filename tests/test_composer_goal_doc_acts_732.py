"""L-chat-732: a goal step and a blank document are acts chat can write; no kind falls into a note search. Fixed clock."""

from __future__ import annotations

import pytest

from tests._clock import pin_clock
from tests._seed_acts_735 import NOW, seed, turns


@pytest.mark.parametrize(("said", "starts"), [
    #: Read aloud: "Add “practise putting” to the goal “Golf”. ..."
    ("add a step to the golf goal: practise putting", "Add “practise putting” to the goal “Golf”"),
    #: A step named with no goal: the one goal that has it.
    ("mark fix the driver slice as done", "Tick off “fix the driver slice” on the goal “Golf”"),
    ("tick off the driver slice step", "Tick off “fix the driver slice” on the goal “Golf”"),
    #: A task that is a reminder still goes the task way.
    ("mark book golf lesson with sam as done", "Mark “Book golf lesson with Sam” done"),
    ("new document called Packing list", "Save the document “Packing list”"),
    ("make a document titled Kit list", "Save the document “Kit list”"),
])
def test_the_act_is_planned(client, session, monkeypatch, said, starts):
    pin_clock(monkeypatch, NOW)
    seed(session)
    got = turns(client, said)[0]["text"]
    #: The line's opener varies ("Ready.", "Lined up."); the act's own words do not.
    assert starts in got, got
