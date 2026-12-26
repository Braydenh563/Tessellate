"""A long paste holds nobody up (L-chat-8402): the general answerer's cost grows with a message's length, not its square."""

from __future__ import annotations

import datetime

import pytest

from tessellate.ai import composer_general, composer_words_alike as likeness
from tests._clock import least_cpu
from tests.test_meaning_first_719 import _ask

DAY = datetime.date(2026, 12, 26)
PASTES = {
    "one letter": "a" * 20_000,
    "figures": "1," * 10_000,
    "figures and gaps": "1,1,1 " * 3_300,
    "gaps": "what is" + " " * 20_000 + "x",
    "prose": "the bread rose well today and " * 600,
    "lines": "a\n" * 10_000,
    "rewrite one letter": "rewrite: " + "b" * 20_000,
    "bullets of figures": "turn this into bullet points: " + "1," * 10_000,
}


@pytest.mark.parametrize("name", PASTES)
def test_a_paste_is_read_in_a_moment(name):
    composer_general.answer("what is a fox", DAY)  # the tables are read once
    cpu, _ = least_cpu(lambda: composer_general.answer(PASTES[name], DAY), under=2.0)
    assert cpu.took < 2.0, cpu.why


def test_a_long_word_is_cut_into_parts_in_a_moment():
    likeness._pieces("bread")
    cpu, _ = least_cpu(lambda: likeness._pieces("ab" * 10_000), under=1.0)
    assert cpu.took < 1.0, cpu.why


def test_a_long_text_is_still_worked_on():
    text = "The bread rose well today. We baked nine loaves and sold eight. " * 60
    assert composer_general.answer(f"turn this into bullet points: {text}", DAY).text.startswith("- The bread rose well")


@pytest.mark.parametrize("name", ["one letter", "figures", "prose"])
def test_a_paste_through_chat(client, name):
    _ask(client, "what is a fox")
    cpu, _ = least_cpu(lambda: _ask(client, PASTES[name]), under=8.0, runs=1)
    assert cpu.took < 8.0, cpu.why
