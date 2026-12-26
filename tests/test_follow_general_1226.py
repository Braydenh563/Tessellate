"""A follow-on to an answer that came from no note is read as the whole question it stands for (L-chat-8402).

Before, "what about France" after "capital of Germany" searched the notes, and so did 17 of the first 20 of these."""

from __future__ import annotations

import datetime
import json

import pytest

from tessellate.ai import composer_follow_general as follow_general

TODAY = datetime.date(2026, 12, 26)
LETTER = "write an email to my landlord about a leaking tap"


@pytest.mark.parametrize(("before", "said", "whole"), [
    (["capital of germany"], "what about france", "capital of france"),
    (["capital of germany", "what about france"], "and italy?", "capital of italy"),
    (["capital of germany"], "and its population", "population of germany"),
    (["population of france"], "and the capital", "what is the capital of france"),
    (["convert 3 metres to inches"], "and in feet", "convert 3 metres to feet"),
    (["convert 3 metres to inches"], "what about 5 metres", "convert 5 metres to inches"),
    (["how many metres in a mile"], "and in a kilometre?", "how many metres in a kilometre"),
    (["what is 15% of 80"], "now 20%", "what is 20% of 80"),
    (["how do you say thank you in french"], "and spanish", "how do you say thank you in spanish"),
    (["how do you say thank you in french"], "and goodbye", "how do you say goodbye in french"),
    (["give me 5 dog names"], "and for cats", "give me 5 cat names"),
    (["who wrote romeo and juliet"], "and hamlet", "who wrote hamlet"),
    (["who wrote romeo and juliet"], "when was it written", "when was romeo and juliet written"),
    (["what does ubiquitous mean"], "and ephemeral", "what does ephemeral mean"),
    (["synonym for happy"], "and sad", "synonym for sad"),
    (["what day is it today"], "and yesterday", "what day is yesterday"),
    (["is a tomato a fruit"], "and a cucumber", "is a cucumber a fruit"),
    (["how many days until christmas"], "and easter", "how many days until easter"),
    ([LETTER], "make it shorter", LETTER.replace("an email", "a short email")),
    ([LETTER], "more formal please", LETTER.replace("an email", "a formal email")),
    (["write a poem about the sea"], "now about rain", "write a poem about rain"),
    (["write a poem about the sea"], "make it funny", "write a funny poem about the sea"),
])
def test_it_stands_for_the_whole_question(before, said, whole):
    assert follow_general.stands_for(said, before, TODAY) == (whole, 0)


@pytest.mark.parametrize(("before", "said"), [
    (["when is my flight to lisbon"], "what about porto"),
    (["capital of germany"], "when is the dentist"),
    (["capital of germany"], "what is photosynthesis"),
    (["how do i boil an egg"], "thanks"),
    (["how do i boil an egg"], "add eggs to my shopping list"),
    (["how far is the moon"], "what did i write about mars"),
    (["whats 5 times 6"], "and plus 4"),
    (["show me my notes"], "another one"),
    ([], "another one"),
])
def test_what_is_the_notebooks_or_stands_alone_is_left(before, said):
    assert follow_general.stands_for(said, before, TODAY) == ("", 0)


def test_the_same_again_is_counted():
    assert follow_general.stands_for("another one", ["tell me a joke", "another"], TODAY) == ("tell me a joke", 2)
    assert follow_general.stands_for("give me 3 more", ["give me 5 dog names"], TODAY) == ("give me 3 dog names", 1)


@pytest.fixture
def talk(client):
    def run(*asked):
        history, said = [], []
        for question in asked:
            with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": history}) as got:
                events = [json.loads(line) for line in got.iter_lines() if line]
            text = "".join(e.get("delta", "") for e in events if e.get("type") == "answer")
            frame = next((e["frame"] for e in events if e.get("type") == "frame" and e.get("frame")), None)
            history.append({"question": question, "answer": text, **({"frame": frame} if frame else {})})
            said.append(text)
        return said
    return run


def test_in_the_chat_the_answers_follow(talk):
    said = talk("capital of germany", "what about france", "and italy?")
    assert "Paris" in said[1] and "Rome" in said[2]


@pytest.mark.parametrize("asked", ["tell me a joke", "give me a riddle", "write a haiku about rain"])
def test_another_is_another(talk, asked):
    said = talk(asked, "another", "one more please")
    assert len(set(said)) == 3, said


def test_after_a_note_it_is_the_notebooks(client, talk):
    client.post("/entries", json={"content": "Trip to Lisbon\nFlight to Lisbon is on 14 March at 9:40."})
    client.post("/entries", json={"content": "Trip to Porto\nFlight to Porto is on 2 April at 7:15."})
    assert "2 April" in talk("when is my flight to Lisbon", "what about Porto")[1]
