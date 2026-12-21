"""L-chat-857: a command typed without the words it needs guides, with examples to tap.

The owner, 2026-10-12: "a command typed with no arguments never fails or guesses".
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
    ("bare", "lead", "chips"),
    [
        ("/made", "Say when", ["/made today", "/made yesterday", "/made this week", "/made last week"]),
        ("/edited", "Say when", ["/edited today", "/edited yesterday", "/edited this week", "/edited last week"]),
        ("/list", "Say which kind", ["/list notes", "/list documents", "/list boards", "/list mind maps", "/list reminders", "/list files"]),
        ("/calc", "Give me a sum", ["/calc 15 * 80 / 100"]),
        ("/find", "Say what to find", ["/find golf"]),
        ("/with", "Say the word or phrase", ["/with golf"]),
        ("/open", "Say which note", ["/open Dentist", "/open Golf"]),
        ("/new", "Say what the note holds", []),
    ],
)
def test_a_bare_command_says_how_and_offers_examples_to_tap(notebook, bare, lead, chips):
    assert _run(notebook, bare).startswith(lead), _run(notebook, bare)
    assert slash.chips(notebook, bare, NOW) == chips


def test_every_command_that_needs_words_guides_when_bare(notebook):
    """The class, not the cases: a usage with a required `<argument>` never answers bare as if it had one."""
    for command in slash.COMMANDS.values():
        if "<" in command.usage:
            said = _run(notebook, f"/{command.name}")
            assert said and said.split()[0] in ("Say", "Give"), (command.name, said)


def test_the_route_sends_a_guide_s_chips(client, notebook):
    said, asks = _events(client, "/made")
    assert said.startswith("Say when") and "/made last week" in asks
