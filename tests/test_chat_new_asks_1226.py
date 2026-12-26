"""Asks from people the reader had never seen: said politely or at length, they reach the same card or the honest line."""

import datetime

import pytest

from tessellate.ai import composer_general
from tessellate.entry import manager

DAY = datetime.date(2026, 12, 26)

ASKS = [
    ("i burnt my finger on the pan", "advice", "running water"),
    ("i got a small cut on my thumb chopping veg, what do i do", "advice", "Stop the bleeding"),
    ("i need to clear out the loft and dont know where to begin", "advice", "one small area"),
    ("brainstorm some cheap date ideas", "advice", "picnic"),
    ("things to do with a bored 8 year old indoors", "advice", "Build a den"),
    ("how should i plan my evening if i get home at 6 and want to be in bed by 10", "advice", "Work back from bedtime"),
    ("how do you hem a pair of trousers", "advice", "Pin all round"),
    ("help me organise a leaving do for a colleague", "advice", "before their last day"),
    ("cycling or running, which is better for bad knees", "advice", "lean to cycling"),
    ("i want to be able to do 20 push ups in a month, i can do 3 now. make me a plan", "advice", "Week 1"),
    ("could you check how much is in my savings account", "cannot", "bank"),
    ("has my takeaway left the restaurant yet", "cannot", "can't track"),
    ("are the trains running on time", "cannot", "live travel times"),
    ("what time does the post office close today", "cannot", "opening hours"),
    ("let's play would you rather", "draft", "Would you rather"),
    ("It's my birthday today and nobody has remembered.", "feeling", "Happy birthday"),
    ("say this nicely: you never do the washing up and i'm fed up", "reword", "Could you try to do the washing up"),
    ("write a birthday card message for my grandad who loves fishing", "draft", "fishing"),
]


@pytest.mark.parametrize(("ask", "kind", "must"), ASKS)
def test_the_ask_is_answered(ask, kind, must):
    made = composer_general.answer(ask, DAY)
    assert made is not None and made.kind == kind
    assert must in made.text


def test_a_hurt_asked_of_the_notes_is_left_to_them():
    assert composer_general.answer("when did tom sprain his ankle", DAY) is None


def test_a_place_whose_hours_they_noted_is_answered_from_the_note(client, session):
    import json

    manager.create_entry(session, "Farm shop\n\nThe farm shop closes at 4 on Sundays")
    session.commit()
    with client.stream("POST", "/chat/stream", json={"question": "what time does the farm shop close", "use_tools": False, "history": []}) as got:
        rows = [json.loads(line) for line in got.iter_lines() if line.strip()]
    said = "".join(row["delta"] for row in rows if row["type"] == "answer")
    assert "closes at 4" in said and "opening hours" not in said
