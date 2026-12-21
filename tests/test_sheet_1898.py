"""L-chat-1898: /sheet makes a document holding one blank three-column table, on Confirm, model off or on.

Hub decision (standing order 3): a sheet is a new document, titled "Sheet" or the words after /sheet,
whose text is one markdown table: a header row, a divider and one empty row. Made only after Confirm.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import board_acts, commands, slash
from tessellate.core.database import Document

NOW = datetime(2026, 10, 17, 12, 0)
TABLE = "| A | B | C |\n| --- | --- | --- |\n|  |  |  |\n"


def _turn(client, question: str) -> list[dict]:
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        return [json.loads(line) for line in response.iter_lines() if line.strip()]


@pytest.mark.parametrize(
    ("typed", "sentence"),
    [("/sheet", "make a sheet"), ("/sheet Budget", "make a sheet called Budget"), ("/sheet Q1 costs", "make a sheet called Q1 costs")],
)
def test_the_command_is_its_sentence(typed, sentence):
    assert slash.spoken(typed) == sentence


@pytest.mark.parametrize(
    ("said", "title"),
    [
        ("make a sheet", "Sheet"),
        ("create a new sheet", "Sheet"),
        ("new sheet called Budget", "Budget"),
        ("start a spreadsheet named Q1 costs", "Q1 costs"),
        ("please make me a blank sheet titled Rota.", "Rota"),
    ],
)
def test_each_sentence_is_a_sheet(said, title):
    found = commands.read(said, NOW)
    assert found and found["intent"] == "make_document" and found["title"] == title and found["body"] == TABLE, found


@pytest.mark.parametrize("said", ["make a sheet of paper", "I need a sheet for the bed", "what is on my sheet", "sheet music for the concert"])
def test_other_words_are_not_a_sheet(said):
    found = commands.read(said, NOW)
    assert not found or found["intent"] != "make_document", found


def test_nothing_is_made_before_confirm(client, session):
    events = _turn(client, "/sheet Budget")
    card = next(e for e in events if e.get("type") == "act")
    assert not card.get("done") and "Budget" in card["label"]
    assert session.query(Document).count() == 0
    response = client.post("/chat/command/run", json={"steps": card["steps"], "skipped": [], "consent_id": card.get("consent_id")})
    assert response.status_code == 200, response.text
    session.expire_all()
    made = session.query(Document).one()
    assert made.title == "Budget" and made.content == TABLE


def test_bare_sheet_is_titled_sheet(client, session):
    card = next(e for e in _turn(client, "/sheet") if e.get("type") == "act")
    client.post("/chat/command/run", json={"steps": card["steps"], "skipped": [], "consent_id": card.get("consent_id")})
    session.expire_all()
    assert session.query(Document).one().title == "Sheet"


def test_the_body_is_the_one_table():
    assert board_acts.SHEET_TABLE == TABLE
