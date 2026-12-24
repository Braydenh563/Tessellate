"""L-chat-731: "it" after a confirmed act is the thing that act made or changed.

"delete it" right after creating a note proposed binning the note the previous
answer cited (the defining "Golf" note). The confirmed act's label is the
newest evidence, ahead of any cited note; with none to name, "it" asks which.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import reading

NOW = datetime(2026, 3, 10, 9, 0)
CITED = ["Golf"]


def _turns(done_act, text="make a note: putter grip feels thin", objects=CITED):
    return [
        {"text": "what is golf?", "objects": CITED},
        {"text": text, "objects": objects, "done_act": done_act},
    ]


@pytest.mark.parametrize(
    ("said", "want"),
    [
        ("delete it", "delete the Putter grip note"),
        ("pin it", "pin the Putter grip note"),
        ("open it", "open the Putter grip note"),
        ("tag it golf", "tag the Putter grip note golf"),
    ],
)
def test_it_is_the_note_just_made(said, want):
    got = reading.follow(said, _turns("Make a new note “Putter grip”: feels thin"), NOW)
    assert got == (want, "pronoun")


def test_a_note_made_without_a_body_is_named_too():
    got = reading.follow("delete it", _turns("Make a new note: “Putter grip”"), NOW)
    assert got == ("delete the Putter grip note", "pronoun")


def test_it_is_the_new_title_after_a_rename():
    got = reading.follow("pin it", _turns("Rename the note “Old name” to “Bus day”"), NOW)
    assert got == ("pin the Bus day note", "pronoun")


def test_with_no_thing_made_a_destructive_it_is_not_the_cited_note():
    got = reading.follow("delete it", _turns("Remind you tomorrow at 6pm: stretch"), NOW)
    assert got is None  # the sentence stands alone, so the composer asks which note


def test_without_a_confirmed_act_it_is_still_the_cited_note():
    got = reading.follow("delete it", [{"text": "what is golf?", "objects": CITED}], NOW)
    assert got == ("delete the Golf note", "pronoun")
