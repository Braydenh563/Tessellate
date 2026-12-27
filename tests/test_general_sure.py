"""A general answer is on exactly what was asked, or the chat owns up and offers the web (L-chat-8402): a wrong answer on
health, safety, the law or who holds an office is worse than none. Every question goes through the whole chat, with notes."""

from __future__ import annotations

import json

import pytest
from datetime import date

from tessellate.ai import composer_general, composer_sure, personal, question_noise, variants
from tessellate.entry import manager

NOTES = (
    "# Biscuit at the vet\nBiscuit weighs 5.8 kg, ideal is 4.5 kg. Cut down on treats.",
    "# Zoo trip\nWe saw the lion and the lions being fed. The lion roared.",
    "# Shopping\nchicken, tuna, grapes, bleach",
)


@pytest.fixture
def say(client, session):
    for note in NOTES:
        manager.create_entry(session, note)
    session.commit()

    def _say(question: str) -> str:
        with client.stream("POST", "/chat/stream", json={"question": question, "history": []}) as got:
            events = [json.loads(line) for line in got.iter_lines() if line.strip()]
        return "".join(e.get("delta", "") for e in events if e["type"] == "answer")

    return _say


def _owns_up(text: str) -> bool:
    return "(#/settings/websearch)" in text and "**Yes" not in text and "**No" not in text


@pytest.mark.parametrize("food", ["grapes", "chocolate", "garlic", "tuna", "cucumber", "salami"])
def test_a_food_is_answered_for_the_food_asked(say, food):
    text = say(f"can cats eat {food}")
    assert "not eaten for about 24 hours" not in text and "General knowledge" in text


@pytest.mark.parametrize("question, says", [
    ("can i give my cat ibuprofen", "**No, never.**"), ("could i give our cat nurofen", "**No, never.**"),
    ("can i give a baby water", "6 months"), ("is it safe to eat raw chicken", "**No.**"), ("can you eat raw chicken", "**No.**"),
    ("what happens if you eat raw chicken", "Is it safe to eat raw chicken? **No.**"), ("what happens if a dog eats chocolate", "poisonous to dogs"),
    ("is it safe to stare at the sun", "Never with bare eyes"), ("how long can you go without sleep", "11 days"),
    ("can i take st john's wort with antidepressants", "**No.**"), ("what age can you work", "part-time work"), ("how old is the eiffel tower", "1889"),
])
def test_the_card_for_just_that_answers(say, question, says):
    assert says in say(question)


@pytest.mark.parametrize("question", [
    "can wallabies eat marshmallows", "is cerium dangerous", "can i donate blood with a cold", "is it safe to drink cold gravy",
    "can i take gaviscon with ibuprofen", "is it safe to eat soil", "should i take vitamins after a concussion", "can police search my shed",
])
def test_with_no_card_for_it_the_chat_says_so_and_offers_the_web(say, question):
    assert _owns_up(say(question))


@pytest.mark.parametrize("question", [
    "who is the prime minister of the uk", "who is the president of france", "who's president of america", "who is the king of norway",
    "who is the ceo of google", "who is the mayor of london", "who is the home secretary", "who is the oldest person alive",
])
def test_who_holds_an_office_now_is_never_named(say, question):
    text = say(question)
    assert text.startswith("Who holds it") and "Wilson" not in text and "Iran" not in text


def test_an_office_in_history_is_still_told():
    assert not personal.of_an_office("who was the first president of the united states")
    assert not personal.of_an_office("who was prime minister when apollo 11 landed")


@pytest.mark.parametrize("asked_well, asked_ill", [
    ("can cats eat garlic", "is garlic bad for cats"), ("can cats eat onions", "are onions toxic to cats"),
])
def test_yes_to_one_way_round_is_no_to_the_other(say, asked_well, asked_ill):
    assert say(asked_well).startswith("**No.**") and say(asked_ill).startswith("**Yes.**")


@pytest.mark.parametrize("question, opens", [
    ("is beer bad for dogs", "Can dogs drink beer? **No"), ("are foxgloves safe", "Are foxgloves poisonous? **Yes"),
    ("is it bad to put foil in the microwave", "Can you put foil in the microwave? **Generally no"),
])
def test_a_fuller_answer_stands_under_the_question_it_answers(say, question, opens):
    assert say(question).startswith(opens)


def test_a_name_from_the_notes_is_answered_from_the_note(say):
    text = say("is biscuit overweight")
    assert "5.8 kg" in text and "4.5 kg" in text


@pytest.mark.parametrize("word", ["loin", "statin", "manger", "bream", "stoat"])
def test_a_real_word_asked_about_is_never_another(say, word):
    assert word in variants.english()
    assert "Taking “" not in say(f"what is a {word}")


@pytest.mark.parametrize("question", ["is it safe to eat raw beef", "is it legal to keep a fox", "are toads poisonous", "is it bad to eat late at night"])
def test_the_apps_own_help_never_answers_for_health_or_the_law(question):
    assert personal.never_the_apps(question)


@pytest.mark.parametrize("question", ["are my notes safe", "how safe are my notes", "are my backups safe", "is my password safe", "is it safe to write my secrets here"])
def test_whether_the_notebook_is_safe_is_still_the_apps_to_say(say, question):
    assert not personal.never_the_apps(question)
    assert not _owns_up(say(question)) and "nothing in your notes" not in say(question)


def test_a_measure_is_not_answered_with_a_place():
    card = {"ask": ["where is the old mill"], "answer": "**Leeds**, by the river."}
    assert composer_sure._no_measure("how old is the old mill", card, card["answer"])
    assert not composer_sure._no_measure("where is the old mill", card, card["answer"])


def test_a_command_is_shown_without_an_error_nobody_named(say):
    text = say("how do i kill a process in linux")
    assert "kill" in text and "error" not in text.lower().split("\n")[0]


@pytest.mark.parametrize("question, first", [("what is the capital of wales", "Cardiff"), ("how far is mars", "million km"), ("what is the capital of quebec", "Quebec City")])
def test_the_thing_asked_comes_first(say, question, first):
    assert first in say(question)[:90]


def test_a_general_answer_is_read_once_a_turn(say, monkeypatch):
    read = []
    kept = composer_general._read_plainly
    monkeypatch.setattr(composer_general, "_read_plainly", lambda *a, **k: read.append(a) or kept(*a, **k))
    say("can hedgehogs drink milk in june")
    assert len({str(a[:1]) for a in read}) == len(read)


@pytest.mark.parametrize("typed", ["can i take st john's wort", "trains to st ives", "is st louis big"])
def test_a_saints_st_is_no_slip(typed):
    assert question_noise.repair(typed) == typed


def test_st_with_no_saint_after_it_is_still_a_slip():
    assert question_noise.repair("shall we meet st noon") == "shall we meet at noon"


def test_a_time_after_can_i_drink_is_not_taken_for_a_food(say, session):
    manager.create_entry(session, "# Penicillin\nI am allergic to penicillin, tell the doctor.")
    session.commit()
    for question in ("can I drink after a tetanus jab", "can i drink on antibiotics"):
        assert "what is in the" not in say(question)


def test_goals_typed_bare_is_not_answered_from_a_note_that_says_the_word(say, session):
    manager.create_entry(session, "# Football\nScored two goals on Saturday.")
    session.commit()
    for question in ("goals", "my goals"):
        assert "Saturday" not in say(question) and "no open goals" in say(question)


def test_the_question_just_answered_is_not_offered_again():
    from tessellate.ai import composer_general

    asks = composer_general.next_asks(composer_general.answer("how do i treat sunburn", date(2026, 12, 27), "s"), "how do i treat sunburn")
    assert "How to treat a sunburn" not in asks
