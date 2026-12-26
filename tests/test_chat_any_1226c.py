"""Asks read past how they are put, with the person's notes first (L-chat-8402)."""

from __future__ import annotations

import datetime

import pytest

from tessellate.ai import composer_general

TODAY = datetime.date(2026, 12, 26)


def said(question: str) -> str:
    made = composer_general.answer(question, TODAY)
    return made.text if made else ""


def test_both_halves_of_an_ask_are_answered_and_the_source_said_once():
    text = said("whats the capital of peru and what currency do they use")
    assert "Lima" in text and "sol" in text and "Press below" not in text
    assert text.count("General knowledge") == 1, text


@pytest.mark.parametrize("question", ["anything about Christmas", "is there anything about money", "anything on tomorrow", "have i got anything on sourdough"])
def test_an_ask_for_anything_about_a_thing_is_the_notebooks(question):
    assert not said(question)


@pytest.mark.parametrize(
    ("question", "word"),
    [
        ("my phone battery dies by lunchtime. What can I do about it?", "bright"),
        ("my neighbour plays loud music at 1am every night, what should i do", "neighbour"),
        ("how do i keep my bike from getting nicked", "D lock"),
        ("how to cook rice on the stove without it going mushy", "rinse"),
        ("how can i stop my cut basil from wilting so fast", "counter"),
        ("my son won't eat vegetables", "without pressure"),
        ("In Python how do I read a text file line by line?", "with open("),
        ("can i take ibuprofen with paracetamol", "Yes, most adults"),
    ],
)
def test_an_everyday_trouble_finds_what_to_do(question, word):
    assert word.lower() in said(question).lower(), said(question)


def test_a_card_on_another_sense_of_a_word_is_not_offered():
    assert "honey" not in said("Roughly how does a fridge keep things cold?").lower()


@pytest.mark.parametrize("question", ["is it normal to talk to yourself", "what's a good name for a goldfish"])
def test_a_card_on_something_else_is_not_the_nearest(question):
    assert "The closest I have" not in said(question)


def test_the_weather_today_is_not_answered_with_things_to_do_in_the_rain():
    assert not said("will it rain today")  # what Chat says of it: tests/test_chat_any_1226e.py


def test_a_name_that_ends_in_the_apps_own_keeps_it():
    from tessellate.ai import composer_request

    assert "Atlas" in composer_request.read("the gist of Project Atlas").raw
    assert "atlas" in composer_request.read("the gist of Project Atlas").low
    assert "atlas" not in composer_request.read("what is entropy, thanks atlas").low


def test_a_word_that_is_not_in_the_dictionary_is_said_to_be_missing():
    assert "I don't have “perspicatious”" in said("what does perspicatious mean")
    assert "I don't have" not in said("what does perspicacious mean")


def test_a_count_in_a_filter_is_no_question_of_grammar():
    assert not said("boards with more than one item")
    assert "oxen" in said("what do you call more than one ox")


def test_an_example_asked_for_is_given():
    assert "example" in said("Define opportunity cost with an example.").lower()
