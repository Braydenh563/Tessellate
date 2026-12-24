"""Each built-in persona's greeting voice sheet (L-chat-954, L-chat-1106): three traits, five banned moves,
ten whole example lines, and nothing the persona can say breaks its own bans."""

import re
from datetime import datetime

import pytest

from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_sheet as sheets
from tessellate.ai import greeting_voice as gv
from tessellate.ai import greeting_voice_tables as tables
from tests.test_greeting_sentences_l765 import sentence_problems


@pytest.mark.parametrize("name", sorted(sheets.SHEETS))
def test_a_sheet_has_three_traits_five_banned_moves_and_ten_whole_lines(name):
    sheet = sheets.SHEETS[name]
    assert len(sheet.traits) == 3 and len(sheet.banned) == 5 and len(sheet.examples) == 10 == len(set(sheet.examples))
    for line in sheet.examples:
        assert not sentence_problems(line), line


@pytest.mark.parametrize("name", sorted(sheets.SHEETS))
def test_no_example_makes_a_banned_move(name):
    sheet = sheets.SHEETS[name]
    for line in sheet.examples:
        for label, pattern in sheet.banned:
            assert not re.search(pattern, line, re.I), (line, label)


@pytest.mark.parametrize("name", sorted(sheets.SHEETS))
def test_every_hello_the_voice_can_say_keeps_the_bans(name):
    sheet = sheets.SHEETS[name]
    said = {p + m for slot in ("morning", "midday", "evening") for p, m in gv._pool(gv.Voice(names=(name,)), slot, gc.NotebookFacts(), datetime(2026, 12, 19, 9))}
    said |= {line for slot in tables.SLOTS.get(name, {}).values() for line in slot}
    for line in said:
        for label, pattern in sheet.banned:
            assert not re.search(pattern, line, re.I), (name, line, label)


def test_a_plain_hello_carries_no_pet_name_for_the_mood_voices():
    pet = re.compile(sheets._PET, re.I)
    for name in ("cheerful", "warm", "calm", "formal"):
        if name in tables.SLOTS:
            for line in (*(line for slot in tables.SLOTS[name].values() for line in slot), *tables.ANY[name]):
                assert not pet.search(line), (name, line)
