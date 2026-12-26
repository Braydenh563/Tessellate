"""Asks said as a story or in two halves, met through Chat's own route or its general reader (L-chat-8402)."""

import datetime
import json
import re

import pytest

from tessellate.ai import answer_brevity, composer_calendar, composer_general, composer_study, question_noise
from tessellate.ai.composer_study_base import Ctx
from tessellate.entry import manager

TODAY = datetime.date(2026, 12, 26)


@pytest.mark.parametrize("ask,held", [
    ("my waist is 27 inches, what is that in cm", "68.58 centimetres"),
    ("he weighs 80 kg. how much is that in stone", "12 st 8.4 lb"),
    ("the oven says 180c what's that in fahrenheit", "356 °F"),
    ("how much interest do i pay on 6000 at 4% simple for 2.5 years", "600.00"),
    ("I need to halve a recipe that uses 3 eggs and 1 1/3 cups of sugar. what do i use", "1 1/2 eggs and 2/3 cup sugar"),
    ("A train leaves at 14:47 and arrives at 18:12. How long is the journey?", "3 hours 25 minutes"),
    ("i went to bed at 11:30pm and woke up at 6:45am how much sleep did i get", "7 hours 15 minutes"),
    ("how long from 9am to 5:30pm", "8 hours 30 minutes"),
    ("I scored 72, 85, 91 and 64 on my tests. what's my average?", "**78**"),
    ("i ran 5, 7 and 6 km this week whats the average", "**6**"),
    ("whats the capital of peru and what currency do they use", "Peru uses"),
    ("tell me to drink more water", "Drink more water."),
    ("Proofread: Their going to loose there deposit if they dont sign untill friday.", "They're going to lose their deposit if they don't sign until Friday."),
])
def test_an_ask_said_as_a_story_is_worked(ask: str, held: str) -> None:
    made = composer_general.answer(ask, TODAY)
    assert made is not None and held in made.text, made


@pytest.mark.parametrize("ask", [
    "my waist is 27 inches and 4 mm, what is that in cm",
    "I scored 72 and 85 on my tests in 2024. what's my average?",
])
def test_a_figure_left_over_is_never_guessed_at(ask: str) -> None:
    made = composer_general.answer(ask, TODAY)
    assert made is None or made.kind != "maths", made


def test_a_letter_kept_short_keeps_its_letter() -> None:
    letter = "**Subject:** Moving my cleaning\n\nHi [name],\n\nCould I move it to next week?\n\nThanks"
    assert answer_brevity.shape_text(letter, frozenset({answer_brevity.SHORT})) == letter
    assert answer_brevity.shape_text("Bread needs time.\n\nMore on bread.", frozenset({answer_brevity.SHORT})) == "Bread needs time."


def test_one_question_at_a_time_asks_one() -> None:
    ctx = Ctx("Can you quiz me on the capitals of Europe? One question at a time.", [], datetime.datetime(2026, 12, 26, 12))
    reply = composer_study.answer(ctx)
    assert reply.text.count("?") == 1 and "Answer:" in reply.text, reply.text
    assert not re.search(r"one question", reply.text, re.I)


def test_a_card_that_is_only_near_waits_for_the_apps_own_readers(client, session) -> None:
    """"start a meeting" is an act of the app's, and "runs longer than 10 km" a count of theirs: neither is the nearest card's."""
    assert "closest I have" not in _chat(client, "start a meeting")


def _chat(client, question: str) -> str:
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as reply:
        events = [json.loads(line) for line in reply.iter_lines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer")


@pytest.mark.parametrize("ask,held,never", [
    ("nobody remembered my birthday", "sorry", "notes I found"),
    ("im bored", "Make something", "Pick something below"),
    ("talk like a pirate and tell me to drink more water", "water", "closest I have"),
    ("ask my dentist by email to move my cleaning to the following week, keep it short", "following week", "couldn't find"),
    ("whats the capital of peru and what currency do they use", "Peru uses", "airport"),
    ("how to make a new branch and switch to it in git", "git", "mind map"),
    ("can you read a pdf i have", "PDF", "not sure I can"),
    ("Can you quiz me on the capitals of Europe? One question at a time.", "Answer:", "5."),
])
def test_chat_itself_answers(client, session, ask: str, held: str, never: str) -> None:
    manager.create_entry(session, "# Mum's birthday\n\nMum's birthday is 9 February. She likes orchids.")
    session.commit()
    said = _chat(client, ask)
    assert held.lower() in said.lower() and never not in said, said


@pytest.mark.parametrize("question", ["what can't you do?", "what cant i do here"])
def test_a_question_about_the_app_is_never_read_as_despair(question):
    made = composer_general.answer(question, TODAY)
    assert made is None or "become very heavy" not in made.text


@pytest.mark.parametrize("question", ["i can't go on", "i cant do this anymore", "I just can't take it any longer"])
def test_despair_is_met_with_the_help_line(question):
    made = composer_general.answer(question, TODAY)
    assert made and "become very heavy" in made.text


@pytest.mark.parametrize("question,held", [
    ("I don't know how to tie a tie", "four-in-hand"),
    ("i dont know what to do with my life", "Hardly anyone knows"),
])
def test_not_knowing_how_is_asking_how(question, held):
    made = composer_general.answer(question, TODAY)
    assert made and held in made.text


def test_the_apps_own_shortcuts_are_not_answered_with_everyones():
    assert composer_general.answer("what is the keyboard shortcut for search?", TODAY) is None
    assert "C copy" in composer_general.answer("shortcut to copy and paste", TODAY).text


def test_an_alarm_with_no_half_of_the_day_is_the_mornings():
    assert "6:30 am" in composer_calendar.restate("set an alarm for 6:30 tomorrow")
    assert " am" not in composer_calendar.restate("set an alarm for 6:30 tonight")
    assert " am" not in composer_calendar.restate("set an alarm for 5 minutes")


@pytest.mark.parametrize("question", ["what does a 40% chance of rain mean", "what's the difference between a 40% chance of rain and it raining 40% of the day"])
def test_what_a_forecast_means_is_knowledge(question):
    made = composer_general.answer(question, TODAY)
    assert made and "four times in ten" in made.text


@pytest.mark.parametrize("question", ["what changed", "what is new this week", "how many checklists", "undo", "add a goal", "status of the to do list", "how much was the car maintenance", "which is the cheapest trip", "is everything packed"])
def test_a_short_ask_about_the_notebook_never_takes_a_card_that_only_shares_a_word(question):
    made = composer_general.answer(question, TODAY)
    assert made is None or made.kind == "near", made


def test_a_bare_name_is_the_note_called_that_before_a_routine_for_anyone(client, session):
    assert "Squat" in _chat(client, "gym routine")
    manager.create_entry(session, "# Gym\n\nGym on Monday, Wednesday and Friday.")
    session.commit()
    assert "Monday" in _chat(client, "gym routine")


def test_the_to_do_list_is_not_respelt():
    assert question_noise.put_right("whats on the to do list") == "whats on the to do list"
