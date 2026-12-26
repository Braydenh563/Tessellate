"""One reader of a request: its act, its object, its form and the text it brings (L-chat-3671)."""

from __future__ import annotations

import pytest

from tessellate.ai.composer_request import read


@pytest.mark.parametrize(("question", "act", "object_"), [
    ("teach me the quadratic equation", "teach", "the quadratic equation"),
    ("hey can you pls explain photosynthesis", "teach", "photosynthesis"),
    ("explian gravity", "teach", "gravity"),
    ("I want you to write an email to my landlord", "write", "an email to my landlord"),
    ("whats the difference between a virus and bacteria", "compare", "a virus and bacteria"),
    ("solve x^2-5x+6=0", "solve", "x^2-5x+6=0"),
    ("how do I remove a red wine stain", "advise", "remove a red wine stain"),
    ("Could you please define ephemeral, thanks", "define", "ephemeral"),
])
def test_the_act_and_its_object(question, act, object_):
    found = read(question)
    assert (found.act, found.object) == (act, object_)


@pytest.mark.parametrize(("question", "given"), [
    ("make this more polite: send me the file now", "send me the file now"),
    ('fix the grammar "he go to school"', "he go to school"),
    ("summarise this\nThe meeting ran long and nobody took notes.", "The meeting ran long and nobody took notes."),
])
def test_text_it_brings_is_kept_apart_from_the_asking(question, given):
    assert read(question).given == given


def test_a_time_or_an_address_is_not_text_to_work_on():
    assert read("remind me at 10:30").given == ""
    assert read("open https://example.com/page").given == ""


def test_the_level_and_the_length_are_read_and_taken_off():
    found = read("explain gravity like im 5")
    assert found.simple and found.object == "gravity"
    found = read("explain gravity in one sentence")
    assert found.brief and found.object == "gravity"


def test_a_word_that_is_real_is_never_mended():
    assert read("fined parking ticket").act == ""


@pytest.mark.parametrize("question", ["", "   ", "?", "\n\n", ":", '""', "a" * 20000])
def test_odd_input_is_read_without_failing(question):
    read(question)
