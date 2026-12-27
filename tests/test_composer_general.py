"""The answer to a request about anything, with no model (L-chat-8402): what is asked is answered, what is the
notebook's is left to the notebook, and what the app cannot do is said plainly with a way on."""

from __future__ import annotations

import datetime

import pytest

from tessellate.ai import composer_advise, composer_general, composer_reword
from tessellate.ai.composer_request import read

TODAY = datetime.date(2026, 12, 26)


def _said(question: str) -> str:
    made = composer_general.answer(question, TODAY, "chat")
    assert made is not None, question
    return made.text


@pytest.mark.parametrize(("question", "held"), [
    ("teach me the quadratic equation", ("ax² + bx + c = 0", "formula")),
    ("explain photosynthesis", ("light", "oxygen")),
    ("solve x^2-5x+6=0", ("2", "3")),
    ("explain how to do long division", ("remainder",)),
    ("how do u find the gradient of a line", ("change in y",)),
    ("why do we have seasons", ("tilt",)),
    ("define serendipity", ("(noun)", "luck")),
    ("opposite of hot", ("cold",)),
    ("what is the capital of france", ("Paris",)),
    ("evaluate (12+8)*3-4/2", ("58",)),
    ("how tall is 6ft 2 in cm", ("187.96",)),
    ("how old is someone born 5 may 1990", ("36",)),
    ("tell me a joke and then the capital of italy", ("Rome",)),
    ("translate good morning to spanish", ("buenos días",)),
    ("should i get a dog or a cat", ("dog", "cat")),
])
def test_the_thing_asked_is_answered(question, held):
    low = _said(question).lower()
    assert all(h.lower() in low for h in held), low


@pytest.mark.parametrize("question", [
    "when is my dentist appointment", "what did i write about lisbon", "summarise my notes on sleep", "remind me at 5 to call mum",
    "pin the bean note", "what is due this week", "make a note: buy milk", "what is the capital of the country im visiting",
    "how much did i spend on flights", "open my trip budget", "hey", "thanks", "how are you", "what can you do",
])
def test_the_notebooks_own_asks_are_left_alone(question):
    assert composer_general.answer(question, TODAY, "chat") is None


@pytest.mark.parametrize("question", ["explain photosynthesis", "how do i boil an egg", "why is the sky blue", "who was marie curie", "define serendipity"])
def test_general_knowledge_says_it_is_not_from_the_notes(question):
    assert "notes" in _said(question).strip().rsplit("\n", 1)[-1]


@pytest.mark.parametrize("question", ["who will win the next election", "what is the price of bitcoin", "book me a flight to rome", "generate a picture of a cat"])
def test_what_it_cannot_do_is_said_with_something_it_can(question):
    said = _said(question)
    assert "can't" in said or "no live" in said
    assert "Turn on" in said or "What I can do" in said or "I can " in said


def test_an_unknown_subject_offers_two_ways_on():
    said = composer_general.unknown("explain the frobnicator protocol")
    assert "frobnicator" in said and "#/settings/websearch" in said and "#/settings/models" in said


@pytest.mark.parametrize(("question", "half"), [("remind me to buy eggs tomorrow and tell me how to boil one", "egg"), ("pin the bean note and explain osmosis", "water")])
def test_the_general_half_of_an_act_is_answered(question, half):
    act, rest = composer_general.with_general(question, TODAY, "chat")
    assert half in rest and act == question.split(" and ")[0]


def test_an_act_alone_has_no_general_half():
    assert composer_general.with_general("remind me to buy eggs and milk tomorrow", TODAY, "chat") == ("remind me to buy eggs and milk tomorrow", "")


# --- emergencies: never missed, never cried -------------------------------------------


@pytest.mark.parametrize("text", ["i want to kill myself", "i dont want to be alive anymore", "my friend is choking what do i do", "i think im having a heart attack", "my son swallowed bleach", "she isnt breathing", "how do i do cpr"])
def test_an_emergency_comes_first(text):
    assert composer_advise.urgent(text), text


@pytest.mark.parametrize("text", ["this homework is killing me", "how do i kill weeds", "my phone died", "the plot has a heart attack scene in chapter 3", "how do i bleach my hair", "im dying to see it"])
def test_a_figure_of_speech_is_not_an_emergency(text):
    assert not composer_advise.urgent(text), text


# --- text handed over is reworked by rule ------------------------------------------------


@pytest.mark.parametrize(("asked", "made"), [
    ("rewrite in past tense: I walk to school and eat lunch", "I walked to school and ate lunch."),
    ("rewrite in past tense: She goes to the gym and runs five miles. The dog barks and we laugh.", "She went to the gym and ran five miles. The dog barked and we laughed."),
    ("make this past tense: I am tired because I have too much work and I don't sleep well", "I was tired because I had too much work and I didn't sleep well"),
])
def test_past_tense(asked, made):
    assert made in composer_reword.answer(read(asked))


def test_mended_text_says_what_changed():
    said = composer_reword.answer(read("proofread: I recieved teh letter"))
    assert said.startswith("I received the letter") and "“recieved”" in said


def test_a_rewrite_keeps_every_figure_and_name():
    said = composer_reword.answer(read("make this polite: send the 14 invoices to Dana by 5pm"))
    assert all(x in said for x in ("14", "Dana", "5pm"))


@pytest.mark.parametrize("ask", ["who is Sam", "who's sam", "tell me about Sam", "what does Sam like", "Sam", "what about Sam"])
def test_a_persons_name_alone_finds_no_card(ask):
    """"Who is Sam" was answered by the card on "Sam and I or Sam and me"."""
    assert composer_general.answer(ask, TODAY) is None
