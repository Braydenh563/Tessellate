"""The ways a person says "save this" and "remember that I ..." in chat, with no model (the 2026-12-22 audits)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands
from tests._chat_acts import ask, run

NOW = datetime(2026, 12, 22, 10, 0)


@pytest.mark.parametrize(("sentence", "content"), [
    ("jot this down: oven runs 10 degrees hot", "Oven runs 10 degrees hot"),
    ("write this down: gate code 4471", "Gate code 4471"),
    ("remember the wifi code is tulip77", "The wifi code is tulip77"),
    ("remember my locker is 14", "My locker is 14"),
    ("don't forget the spare key is under the pot", "The spare key is under the pot"),
    ("log that I ran 5 km in 27:10 today", "I ran 5 km in 27:10 today"),
    ("record that I took ibuprofen at 9am", "I took ibuprofen at 9am"),
    ("keep in mind that Tom is vegetarian", "Tom is vegetarian"),
    ("remember that I parked in row C", "I parked in row C"),
    ("capture: idea for the garden", "Idea for the garden"),
    ("put this in my notes: paint colour is Skylight 205", "Paint colour is Skylight 205"),
    ("save this to my notes: paint colour is Skylight 205", "Paint colour is Skylight 205"),
    ("add paint colour is Skylight 205 to my notes", "Paint colour is Skylight 205"),
    ("save paint colour Skylight 205 as a note", "Paint colour Skylight 205"),
    ("new note buy oat milk", "Buy oat milk"),
    ("quick note the car is due an MOT", "The car is due an MOT"),
    ("memo: ring the school", "Ring the school"),
])
def test_a_loose_save_this_is_a_new_note(sentence, content):
    found = commands.read_typed(sentence, NOW)
    assert found and found["intent"] == "new_note" and found["content"] == content, found


def test_remember_my_name_is_the_name():
    assert commands.read("remember my name is Sam", NOW) == {"intent": "set_name", "name": "Sam"}


@pytest.mark.parametrize(("sentence", "content"), [
    ("add a note to self - call the bank", "Call the bank"),
    ("note to self: call the bank", "Call the bank"),
    ("start a note for the kitchen snag list", "Kitchen snag list"),
    ("make a note for me that the bins go out on Thursday", "The bins go out on Thursday"),
    ("make a note for my meeting: bring the laptop", "For my meeting: bring the laptop"),
    ("make a note for mum", "For mum"),
])
def test_the_words_of_the_asking_are_not_the_title(sentence, content):
    assert commands.read(sentence, NOW)["content"] == content


def test_a_note_for_me_about_something_asks_what_it_says(client):
    line, act = ask(client, "can you write a note for me about the meeting")
    assert act is None and "note say" in line


@pytest.mark.parametrize("sentence", [
    "remember when we went to Rome?", "remember the wifi code?", "what did I log that day", "capture rate", "record player",
    "save this", "new notes this week", "remember my name is Sam", "note to self is a good film", "do you remember the wifi code is tulip77?",
])
def test_a_question_or_a_name_is_not_a_new_note(sentence):
    found = commands.read(sentence, NOW)
    assert found is None or found["intent"] != "new_note", found


@pytest.mark.parametrize(("sentence", "said"), [
    ("remember that I am allergic to nuts", "I am allergic to nuts"),
    ("remember I don't eat meat", "I don't eat meat"),
    ("keep in mind that I live in Leeds", "I live in Leeds"),
    ("remember that I prefer short answers", "I prefer short answers"),
])
def test_what_is_so_of_the_person_is_offered_to_what_it_remembers(client, sentence, said):
    line, act = ask(client, sentence)
    assert act and act["steps"] == [{"name": "save_user_preference", "arguments": {"preference": said}}], line
    assert f"that {said}" in act["label"]
    run(client, act["steps"])


def test_a_note_typed_on_several_lines_keeps_them(client):
    for typed, kept in (
        ("jot this down: milk\neggs\n- bread", "Milk\neggs\n- bread"),
        ("new note: # Plan\n\n- one\n- two", "# Plan\n\n- one\n- two"),
        ("save this as a note: # Plan\n\n- one", "# Plan\n\n- one"),
    ):
        line, act = ask(client, typed)
        assert act, line
        assert act["steps"][0]["arguments"]["content"] == kept
