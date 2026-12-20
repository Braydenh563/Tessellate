"""L-chat-768: a persona's line never makes a wrong claim about the hour or the outdoors.

"Glad to help, sleepyhead. Night night." at 09:30, "Sleep well." at 15:30 and "Big day ahead." at 22:30 were sign-offs and
openers said at any hour. Every persona's small talk (all five kinds) and answer opener is enumerated at four fixed hours
over many chats; the pools are filtered by `persona_clock`.
"""

from __future__ import annotations

import re

import pytest

from tessellate.ai import greeting_voice as gv
from tessellate.ai import persona_answer, persona_clock, persona_smalltalk
from tessellate.ai import persona_voices as pv

NIGHT = re.compile(r"\b(?:night night|goodnight|good night|sweet dreams|sleep well|sleep tight|bedtime|tonight|at this hour|nap time|lights out)\b", re.I)
MORNING = re.compile(r"\b(?:good morning|big day ahead|rise and shine|early bird)\b", re.I)
BLENDS = [(n,) for n in pv.NAMES] + [("pirate", "tired"), ("coach", "warm"), ("analyst",), ("grumpy", "pirate")]
HOURS = (3, 9, 15, 22)


@pytest.mark.parametrize("hour", HOURS)
def test_no_small_talk_line_claims_the_wrong_hour(hour: int) -> None:
    bad = []
    for names in BLENDS:
        for kind in persona_smalltalk.KINDS:
            for chat in range(6):
                said = persona_smalltalk.line(kind, names, f"{kind} {chat}", [], f"chat {chat}", hour)
                late = hour >= 21 or hour < 5
                if (NIGHT.search(said) and not late) or (MORNING.search(said) and not 5 <= hour < 12) or persona_clock.OUTSIDE.search(said):
                    bad.append((names, kind, hour, said))
    assert bad == []


@pytest.mark.parametrize("hour", HOURS)
def test_no_answer_opener_claims_the_wrong_hour(hour: int) -> None:
    bad = []
    for names in BLENDS:
        for chat in range(30):
            said = persona_answer.dressed("You wrote that the bread takes fifty minutes [1].", gv.Voice(names=names), f"chat {chat}", hour=hour)
            head = said.split("\n\n")[0]
            if head != said and ((NIGHT.search(head) and not (hour >= 21 or hour < 5)) or (MORNING.search(head) and not 5 <= hour < 12)):
                bad.append((names, hour, head))
    assert bad == []


def test_a_line_that_claims_nothing_fits_any_hour_and_a_clock_line_needs_its_hour() -> None:
    assert persona_clock.fits("Glad to help.", None) and persona_clock.fits("Glad to help.", 15)
    assert not persona_clock.fits("Sleep well.", 15) and persona_clock.fits("Sleep well.", 23) and not persona_clock.fits("Sleep well.", None)
    assert not persona_clock.fits("Big day ahead.", 22) and persona_clock.fits("Big day ahead.", 8)
