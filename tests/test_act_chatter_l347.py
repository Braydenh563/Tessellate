"""L-chat-347: a greeting, a filler or the assistant's name before an act does not change what act it is."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands

NOW = datetime(2026, 12, 6, 9, 0)
ACTS = {
    "delete the Dune note": "delete",
    "pin the Dune note": "pin",
    "tag the dune note books": "tag",
    "new note: buy milk": "new_note",
    "rename tag books to reads": "rename_tag",
    "remind me to call Anna tomorrow": "reminder",
}
LEADS = ["hey, ", "hey ", "ok, ", "okay ", "atlas, ", "hey atlas, ", "hi atlas ", "um, ", "hello, ", "ok atlas please "]


@pytest.mark.parametrize("lead", LEADS)
@pytest.mark.parametrize("act", sorted(ACTS))
def test_a_lead_word_does_not_hide_the_act(lead, act):
    found = commands.read(lead + act, NOW)
    assert found and found["intent"] == ACTS[act], (lead + act, found)


def test_a_bare_greeting_is_still_no_act():
    assert commands.read("hey atlas", NOW) is None
    assert commands.read("ok", NOW) is None
