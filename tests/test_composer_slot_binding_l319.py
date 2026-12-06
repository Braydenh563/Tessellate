"""Slot answers bind the figure to what was asked (L-chat-319, composer audit 2026-12-06 #3).

The figure answered is the one in the clause holding the asked verb or noun
("steam 6 minutes", not the pan fry's 3), a stated habit ("twice a day") beats
a count of diary mentions, a stated length ("1500 words") beats the note's own
length, a count of visits counts every visit, and a table row reads as label
and column with the newest column winning. Several subjects and phrasings, in
Ask and in Chat, no model. Fixed clock: Thursday 29 October 2026, 10:00."""

from __future__ import annotations

import pytest

import datetime as dt

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

D = dt.datetime
MODES = pytest.mark.parametrize("chat", [False, True], ids=["ask", "chat"])


@pytest.fixture
def notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 10, 29, 10, 0, 0))

    def build(notes):
        for text, when in notes:
            entry = manager.create_entry(session, text, "Personal")
            entry.created_at = entry.updated_at = when
        session.commit()
        return lambda question, chat=False: _ask(client, question, **({} if chat else {"notes_only": True, "answer_from": "notes"}))["text"]

    return build

STEAM = [
    ("Pan fry the dumplings for 3 minutes. Or steam them for 6 minutes.", "steam", "6 minutes", "3 minutes"),
    ("Dumplings: pan fry 3 minutes, steam 6 minutes.", "steam", "6 minutes", "3 minutes"),
    ("Steam the dumplings for 6 minutes, or pan fry them for 3 minutes.", "pan fry", "3 minutes", "6 minutes"),
    ("Boil the dumplings for 4 minutes; steam them for 9 minutes.", "steam", "9 minutes", "4 minutes"),
]


@MODES
@pytest.mark.parametrize(("text", "verb", "want", "other"), STEAM)
def test_the_figure_is_the_asked_verbs(notebook, text, verb, want, other, chat):
    said = notebook([(f"# Dumplings\n\n{text}", D(2026, 10, 20, 9))])(f"how long do I {verb} dumplings", chat)
    assert want in said.split(",")[0], said


HABITS = [("mist", "Mossy", "Mist mossy twice a day.", "twice a day", "Misted mossy this morning."),
          ("water", "Fern", "Water the fern every three days.", "every three days", "Watered the fern today.")]


@MODES
@pytest.mark.parametrize(("verb", "name", "rule", "want", "diary"), HABITS)
def test_a_stated_habit_beats_a_count(notebook, verb, name, rule, want, diary, chat):
    said = notebook([(f"# {name} care sheet\n\n{rule} Keep out of direct sun.", D(2026, 10, 1, 9)),
                     (f"# Diary\n\n{diary}", D(2026, 10, 29, 8))])(f"how often do I {verb} {name.lower()}", chat)
    assert want in said, said
    assert "about every" not in said, said


@MODES
@pytest.mark.parametrize(("thing", "rule", "want"), [("essay", "The essay on rivers must be 1500 words.", "1500 words"),
                                                    ("report", "The report should come to about 3000 words.", "3000 words")])
def test_a_stated_length_beats_the_notes_own(notebook, thing, rule, want, chat):
    said = notebook([(f"# {thing.capitalize()} outline\n\n{rule} Intro, three sections, close.", D(2026, 10, 20, 9))])(f"how many words is the {thing}", chat)
    assert want in said, said


@MODES
@pytest.mark.parametrize("place", ["gym", "pool"])
def test_a_count_of_visits_counts_every_visit(notebook, place, chat):
    said = notebook([(f"{place.capitalize()}, bench 60 kg.", D(2026, 10, 5, 9)), (f"{place.capitalize()} today, squats.", D(2026, 10, 12, 9)),
                     (f"Went to the {place}, felt good.", D(2026, 10, 19, 9))])(f"how many times did I go to the {place} in October", chat)
    assert "three times" in said or "3 times" in said, said


TABLE = "# Gym log\n\n| Lift | 1 Oct | 15 Oct | 26 Oct |\n| --- | --- | --- | --- |\n| Bench | 55 kg | 67.5 kg | 70 kg |\n| Squat | 80 kg | 85 kg | 90 kg |"


@MODES
@pytest.mark.parametrize(("lift", "want", "old"), [("bench", "70 kg", "55 kg"), ("squat", "90 kg", "80 kg")])
def test_a_table_row_reads_label_and_newest_column(notebook, lift, want, old, chat):
    said = notebook([(TABLE, D(2026, 10, 26, 9))])(f"how much can I {lift}", chat)
    assert want in said and "26 Oct" in said, said
    assert said.find(want) < said.find(old) if old in said else True, said
