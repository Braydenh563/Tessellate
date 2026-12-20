"""L-chat-772: a persona's answer carries at most one line of its own, never a closer, never on a list or table."""

from __future__ import annotations

import pytest

from tessellate.ai import persona_answer
from tessellate.ai import persona_voices as pv
from tessellate.ai.greeting_voice import Voice

BODY = "Your boiler was serviced in March."
LIST = "- boiler: March\n- roof: June\n- gutters: May"
TABLE = "| item | when |\n| --- | --- |\n| boiler | March |"


def _voices() -> list[Voice]:
    return [Voice(names=(n,)) for n in pv.NAMES] + [Voice(names=("pirate", "tired")), Voice(names=("coach", "warm"))]


@pytest.mark.parametrize("hour", (3, 9, 15, 22))
def test_one_opening_at_most_and_no_closer_over_many_turns(hour: int) -> None:
    bad = []
    for voice in _voices():
        for chat in range(5):
            for turn in range(12):
                out = persona_answer.dressed(BODY, voice, f"chat {chat}", turn=turn, hour=hour)
                paras = out.split("\n\n")
                if len(paras) > 2 or paras[-1] != BODY or (turn % 3 and out != BODY):
                    bad.append((voice.names, chat, turn, out))
    assert bad == []


def test_no_line_on_a_list_or_a_table() -> None:
    for voice in _voices():
        for text in (LIST, TABLE):
            for turn in range(6):
                assert persona_answer.dressed(text, voice, "c", turn=turn, hour=10) == text
