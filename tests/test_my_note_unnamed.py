"""An act on "my note" with no name asks which note. "I want to file my note under Work" was answered "I found no note
about “note”", and pin, tag and delete looked for a note about “my” (Qwen2.5-7B run, 2026-12-26)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import commands
from tessellate.core.database import Entry

NOW = datetime(2026, 12, 26, 12)


@pytest.mark.parametrize(
    "said",
    ["I want to file my note under Work", "move the note to Work", "file my notes under Work", "pin my note", "delete my note", "archive the note",
     "tag my note health", "tag my note with health", "rename my note to Gym"],
)
def test_an_unnamed_note_is_read_as_the_attached_one(said):
    parsed = commands.read(said, NOW)
    assert parsed.get("these") is True and "about" not in parsed, parsed


@pytest.mark.parametrize("said", ["file my note under Work", "pin my note", "delete the note", "tag my note health", "rename my note to Gym"])
def test_with_nothing_attached_it_asks_which_note(session, said):
    session.add(Entry(content="My old note about note taking"))
    session.commit()
    out = commands.plan(session, commands.read(said, NOW))
    assert "Which note do you mean?" in out["line"] and "card" not in out, out


@pytest.mark.parametrize("said", ["file my note under Work", "pin my note", "tag my note health", "rename my note to Gym"])
def test_with_one_attached_it_is_the_one_meant(session, said):
    session.add_all([kept := Entry(content="The dentist is on 21 January"), Entry(content="My old note")])
    session.commit()
    out = commands.plan(session, commands.read(said, NOW), note_ids=[kept.id])
    assert "dentist" in out["line"].lower() and out.get("card"), out


@pytest.mark.parametrize(
    ("said", "about"),
    [("move my dentist note to Work", "dentist"), ("pin my note about the dentist", "dentist"), ("tag my note about the dentist with health", "dentist")],
)
def test_a_named_note_is_still_found_by_its_name(said, about):
    assert commands.read(said, NOW).get("about") == about
