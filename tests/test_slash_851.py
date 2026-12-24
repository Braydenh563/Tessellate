"""L-chat-851: the ten slash commands the 2026-10-12 list named and the registry lacked
(edited, list, with, time, open, starred, thisweek, onthisday, questions, new).

Seven answer exactly from the notebook. Three (and /list) are sentences in
disguise: the turn reads them as the plain words they stand for, so a typed
command and the sentence share one path, the Confirm step of an act included.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import slash
from tessellate.entry import manager

NOW = datetime(2026, 10, 17, 12, 0)
NAMES = ("edited", "list", "with", "time", "open", "starred", "thisweek", "onthisday", "questions", "new")


@pytest.fixture()
def dated(session):
    made = [
        manager.create_entry(session, "# Golf\n\nNine holes with Sam. Did Sam pay for the buggy?", "Sport", ["golf"]),
        manager.create_entry(session, "# Dentist\n\nCheck-up on Tuesday.\nIs the night guard covered?"),
        manager.create_entry(session, "# Camping\n\nA tent that folds itself."),
        manager.create_entry(session, "# Old idea\n\nA kettle that sings."),
    ]
    for entry, day in zip(made, (datetime(2026, 10, 17, 9), datetime(2026, 10, 13, 9), datetime(2025, 10, 17, 9), datetime(2024, 10, 17, 9)), strict=True):
        entry.created_at = day
    made[0].pinned = True
    made[1].edited_at = datetime(2026, 10, 16, 8, 0)
    session.commit()
    return made


def _run(session, text):
    return slash.answer(session, text, NOW, typed_only=True)


def _say(client, question: str) -> tuple[str, list[str]]:
    text, kinds = [], []
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                kinds.append(event.get("type"))
                if event.get("type") == "answer":
                    text.append(event["delta"])
    return "".join(text), kinds


def test_the_ten_are_in_the_one_registry():
    for name in NAMES:
        assert name in slash.COMMANDS, name


def test_edited_lists_what_a_person_changed_in_the_span(session, dated):
    said = _run(session, "/edited yesterday")
    assert said.startswith("You edited one note yesterday:") and "Dentist" in said and "Golf" not in said
    assert _run(session, "/edited").startswith("Say when")
    assert "couldn't read" in _run(session, "/edited bananas")
    assert _run(session, "/edited in March").startswith("You edited no notes")


def test_with_shows_the_line_that_holds_the_words(session, dated):
    said = _run(session, '/with "night guard"')
    assert said.startswith("One note holds “night guard”:") and "Is the night guard covered?" in said and "Golf" not in said
    assert _run(session, "/with sam").count("Sam") >= 2  # both lines of the one note
    assert _run(session, "/with").startswith("Say the word or phrase")
    assert _run(session, "/with zebra") == "No note holds “zebra”."


def test_starred_is_the_pin_and_thisweek_is_made_this_week(session, dated):
    assert _run(session, "/starred") == _run(session, "/pinned")
    assert _run(session, "/thisweek") == _run(session, "/made this week")
    assert "Golf" in _run(session, "/thisweek") and "Camping" not in _run(session, "/thisweek")


def test_onthisday_is_this_date_in_earlier_years(session, dated):
    said = _run(session, "/onthisday")
    assert said.startswith("On 17 October in earlier years you wrote two notes:")
    assert "Camping" in said and "Old idea" in said and "Golf" not in said
    assert said.index("2025") < said.index("2024")
    dated[2].created_at = dated[3].created_at = datetime(2025, 3, 1, 9)
    session.commit()
    assert _run(session, "/onthisday") == "You wrote nothing on 17 October in earlier years."


def test_questions_lists_the_lines_that_ask(session, dated):
    said = _run(session, "/questions")
    assert said.startswith("Two questions in your notes:")
    assert "Is the night guard covered?" in said and "Did Sam pay for the buggy?" in said and "#/notes/" in said
    for entry in dated:
        entry.content = "# Plain\n\nNo asking here."
    session.commit()
    assert _run(session, "/questions") == "No line in your notes ends in a question mark."


@pytest.mark.parametrize(
    ("typed", "sentence"),
    [
        ("/time perth", "what's the time in perth"),
        ("/time", "what time is it"),
        ("/open dentist", "open dentist"),
        ("/new buy milk and eggs", "create a note: buy milk and eggs"),
        ("/list boards", "list my boards"),
        ("/list mind maps", "list my mind maps"),
        ("/LIST Documents", "list my documents"),
    ],
)
def test_a_sentence_command_is_read_as_its_sentence(typed, sentence):
    assert slash.spoken(typed) == sentence


@pytest.mark.parametrize("left", ["/recent 3", "/usr/bin/python", "what's the time", "/open", "/new", "/list", "/list everything", "/frobnicate x"])
def test_everything_else_is_left_as_typed(left):
    assert slash.spoken(left) == left


def test_a_bare_or_unreadable_sentence_command_says_how_to_type_it(session):
    assert _run(session, "/open").startswith("Say which note")
    assert _run(session, "/new").startswith("Say what the note holds")
    assert "notes, documents, boards, mind maps, reminders or files" in _run(session, "/list")
    assert "notes, documents, boards, mind maps, reminders or files" in _run(session, "/list everything")
    assert _run(session, "/time perth") is None and _run(session, "/new buy milk") is None


def test_the_route_answers_a_sentence_command_as_the_sentence(client, session, dated):
    said, _ = _say(client, "/time perth")
    assert "Perth" in said and "no /time" not in said
    said, _ = _say(client, "/open dentist")
    assert "Dentist" in said and said == _say(client, "open dentist")[0]
    said, kinds = _say(client, "/new buy milk and eggs")
    assert "act" in kinds and "Buy milk and eggs" in said  # waits for Confirm like every act
    said, _ = _say(client, "/list reminders")
    assert "reminder" in said.lower() and "no /list" not in said
    said, _ = _say(client, "/questions")
    assert said.startswith("Two questions in your notes:")
