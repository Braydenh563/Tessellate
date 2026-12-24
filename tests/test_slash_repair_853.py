"""L-chat-853: a mistyped command is put right, or offered as chips.

The owner, 2026-10-12: "There is no /recnt. Did you mean /recent?" with the nearest as
tappable chips; when one reading is clearly right it is run and said so ("Read as
/recent 5.").
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import slash
from tessellate.entry import manager

NOW = datetime(2026, 10, 17, 12, 0)


@pytest.fixture()
def notebook(session):
    manager.create_entry(session, "# Golf\n\nNine holes with Sam.", "Sport", ["golf"])
    manager.create_entry(session, "# Dentist\n\nCheck-up on Tuesday.")
    session.commit()
    return session


def _run(session, text):
    return slash.answer(session, text, NOW, typed_only=True)


def _events(client, question: str) -> tuple[str, list[str]]:
    text, asks = [], []
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                if event.get("type") == "answer":
                    text.append(event["delta"])
                if event.get("type") == "offer" and event["offer"].get("kind") == "ask":
                    asks += event["offer"]["asks"]
    return "".join(text), asks


@pytest.mark.parametrize(
    ("typed", "read"),
    [("/recnt 1", "/recent 1"), ("/recentt 1", "/recent 1"), ("/rceent 1", "/recent 1"), ("/untaged", "/untagged"), ("/pined", "/pinned"), ("/yesterdya", "/yesterday"), ("/catgories", "/categories")],
)
def test_one_clear_reading_is_run_and_said(notebook, typed, read):
    said = _run(notebook, typed)
    assert said.startswith(f"Read as {read}.\n\n"), said
    assert said.split("\n\n", 1)[1] == _run(notebook, read)


@pytest.mark.parametrize(("typed", "offered"), [("/to", {"/todo", "/tools"}), ("/ta", {"/tags"}), ("/mad", {"/made"})])
def test_a_slip_with_no_single_reading_offers_the_nearest(notebook, typed, offered):
    said = _run(notebook, typed)
    assert said.startswith(f"There's no {typed} command. Did you mean "), said
    for name in offered:
        assert name in said.split("\n")[0]
        assert name in slash.chips(notebook, typed, NOW)


def test_a_word_near_nothing_keeps_the_list_and_offers_help(notebook):
    said = _run(notebook, "/frobnicate")
    assert said.startswith("There's no /frobnicate command. Type one of these")
    assert slash.chips(notebook, "/frobnicate", NOW) == ["/help"]


def test_the_argument_rides_on_the_chip(notebook):
    assert "/todo" in slash.chips(notebook, "/to", NOW)
    assert "/made last week" in slash.chips(notebook, "/mad last week", NOW)


def test_a_mistyped_sentence_command_is_offered_not_guessed(notebook):
    """`/tme perth` cannot be run here (the turn answers a sentence command), so it is offered whole."""
    assert slash.spoken("/tme perth") == "/tme perth"
    assert _run(notebook, "/tme perth").startswith("There's no /tme command. Did you mean /time?")
    assert slash.chips(notebook, "/tme perth", NOW) == ["/time perth"]


def test_a_right_command_and_plain_words_carry_no_repair_chips(notebook):
    assert slash.chips(notebook, "/recent 2", NOW) == []
    assert slash.chips(notebook, "which notes have no tags", NOW) == []


def test_the_route_sends_the_chips(client, notebook):
    said, asks = _events(client, "/to")
    assert said.startswith("There's no /to command. Did you mean ") and "/todo" in asks and "/tools" in asks
    said, asks = _events(client, "/recnt 1")
    assert said.startswith("Read as /recent 1.") and "Dentist" in said
