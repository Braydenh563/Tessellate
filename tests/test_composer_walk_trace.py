"""Trace's "Generate from path" with no model (the owner, 2026-11-30): the path's
notes were written in the order the instruction's words ranked them, with a
closing line saying no note mentions "narrative". The flag `path_steps` asks for
a walk: the notes in path order, one cited step each, nothing outside the path.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_walk
from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

TODAY = date(2026, 11, 30)
ASK = (
    "Write a cohesive, publishable narrative weaving these thoughts together. Follow the exact order "
    "the notes are attached in."
)
PATH = [
    "# Harbor ferry\n\nThe ferry leaves at 7:40. The crossing takes twenty minutes.",
    "# Commute plan\n\nI leave home by 7:15 to reach the harbor in time.",
    "# Morning routine\n\nWake at 6:30 and run for half an hour.",
    "# Sleep schedule\n\nBed by 10:30 keeps the early wake up easy.",
]
OUTSIDE = "# Gym log\n\nBench press went up five kilos. Ferry and commute and narrative all missing here."


def _seed(session) -> list[int]:
    ids = [manager.create_entry(session, text).id for text in PATH]
    manager.create_entry(session, OUTSIDE)
    session.commit()
    return ids


def _walk(client, ids, steps):
    return _ask(client, ASK, note_ids=ids, attached_notes_only=True, path_steps=steps, use_tools=False)


def test_the_walk_follows_the_path_in_order(client, session):
    ids = _seed(session)
    events = _walk(client, ids, ["the commute depends on the ferry", "", "sleep sets the wake time"])
    text = events["text"]
    order = [text.index(name) for name in ("Harbor ferry", "Commute plan", "Morning routine", "Sleep schedule")]
    assert order == sorted(order), text


def test_every_step_is_cited_and_nothing_outside_the_path_is(client, session):
    ids = _seed(session)
    events = _walk(client, ids, ["", "", ""])
    rows = events["grounding"][0]["sentences"]
    cited = {row["note_id"] for row in rows}
    assert cited == set(ids), cited
    assert "Gym log" not in events["text"] and "Bench press" not in events["text"]


def test_no_related_panel_names_a_note_outside_the_path(client, session):
    ids = _seed(session)
    events = _walk(client, ids, ["", "", ""])
    assert not events.get("related"), events.get("related")


def test_the_instruction_words_are_not_searched_for(client, session):
    ids = _seed(session)
    text = _walk(client, ids, ["", "", ""])["text"]
    assert "None of these notes" not in text and "narrative" not in text.lower(), text


def test_a_link_reason_is_quoted_as_the_persons_and_a_missing_one_is_left_out(client, session):
    ids = _seed(session)
    text = _walk(client, ids, ["the commute depends on the ferry", "", ""])["text"]
    assert "“the commute depends on the ferry”" in text, text
    assert text.count("The link between them says") == 1, text


def test_the_shape_is_a_walk_in_sentence_case_without_dashes(client, session):
    ids = _seed(session)
    text = _walk(client, ids, ["the routine feeds the commute", "", ""])["text"]
    assert "\u2014" not in text and "!" not in text, text
    assert text.startswith("Here is the path"), text
    assert text.count("It starts with ") == 1 and text.count("It ends at ") == 1
    assert text.count("From there it reaches ") == 2
    for paragraph in re.split(r"\n\n+", text.strip()):
        assert paragraph[:1].isupper(), paragraph


def test_the_walk_quotes_at_most_two_sentences_of_a_step():
    notes = [{"id": 1, "content": "# A\n\nOne is a thing. Two is a thing too. Three is a third thing."}, {"id": 2, "content": "# B\n\nFour is the last thing."}]
    got = composer_walk.walk(notes, [""], today=TODAY)
    assert got["text"].count("Three is") == 0 and got["text"].count("Two is") == 1, got["text"]


def test_a_single_note_is_not_a_path():
    assert composer_walk.walk([{"id": 1, "content": "# A\n\nOne is a thing."}], [], today=TODAY) is None


def test_without_the_flag_the_answer_is_the_ordinary_one(client, session):
    ids = _seed(session)
    events = _ask(client, ASK, note_ids=ids, attached_notes_only=True, use_tools=False)
    assert "Here is the path" not in events["text"]
