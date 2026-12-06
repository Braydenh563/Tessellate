"""L-chat-325 (composer audit 2026-12-06, #9): the name respeller never turns an
everyday or notebook word into a shorter name, and still fixes a real slip."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_names

NAMES = frozenset({"moss", "hannah"})


@pytest.mark.parametrize("question", ["how big is mossy", "what is linked to Mossy", "which is most urgent"])
def test_a_word_one_letter_off_a_shorter_name_is_left_alone(question):
    assert composer_names.respell(question, NAMES) == question


def test_a_notebook_word_is_left_alone():
    assert composer_names.respell("what about hanah", NAMES, known=frozenset({"hanah"})) == "what about hanah"


def test_a_real_slip_of_a_name_is_still_read():
    fixed: list = []
    assert composer_names.respell("what about hanna", NAMES, fixed) == "what about hannah"
    assert fixed
