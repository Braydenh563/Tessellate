"""L-chat-855: a command's answer is also reachable in ordinary words.

The owner, 2026-10-12: "the composer must be able to do anything a / command does and
infer the command from ordinary language"; one registry, two entrances. A probe of 35
everyday sentences (2026-12-20, no model) found four commands with no entrance in words:
/questions, /onthisday, /starred said as "which notes are starred", and /help.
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
    manager.create_entry(session, "# Dentist\n\nCheck-up on Tuesday. Is the night guard covered?")
    manager.create_entry(session, "# Golf\n\nNine holes with Sam.", "Sport", ["golf"])
    session.commit()
    return session


@pytest.mark.parametrize(
    ("said", "command"),
    [
        ("which notes have questions in them", "questions"),
        ("what questions have I asked in my notes", "questions"),
        ("what open questions do I have", "questions"),
        ("show me the questions in my notes", "questions"),
        ("what did I write on this day", "onthisday"),
        ("on this day", "onthisday"),
        ("show me this day in past years", "onthisday"),
        ("what was I writing a year ago today", "onthisday"),
        ("which notes are starred", "pinned"),
        ("what notes have I starred", "pinned"),
        ("what commands are there", "help"),
        ("list the slash commands", "help"),
        ("which notes have no links", "orphans"),
        ("show me notes that nothing links to", "orphans"),
    ],
)
def test_the_sentence_is_the_command(notebook, said, command):
    assert slash.infer(said) == (command, "")
    assert slash.answer(notebook, said, NOW) == slash.answer(notebook, f"/{command}", NOW)


@pytest.mark.parametrize(
    "said",
    [
        "what questions should I ask the dentist",
        "what did the dentist say on this day last week",
        "star the golf note",
        "what does the command line do",
        "which notes link to golf",
        "any questions?",
    ],
)
def test_a_sentence_about_something_else_is_left_alone(said):
    assert slash.infer(said) is None


def test_every_command_that_lists_has_an_entrance_in_words(client, notebook):
    """The class: no notebook command's plain sentence comes back as a failed search."""
    words = {
        "recent": "show my recent notes", "count": "how many notes do I have", "made": "what did I make today",
        "untagged": "any untagged notes?", "today": "what did I write today", "yesterday": "what did I write yesterday",
        "find": "which notes mention night guard", "pinned": "which notes are pinned", "oldest": "what is my oldest note",
        "random": "give me a random note", "tags": "what are my tags", "categories": "what categories do I have",
        "todo": "show my open todos", "due": "what's due", "calc": "what is 15% of 80", "stats": "stats",
        "orphans": "which notes have no links", "edited": "what have I edited today", "with": "notes with the phrase night guard",
        "starred": "which notes are starred", "thisweek": "what did I write this week", "onthisday": "what did I write on this day",
        "questions": "which notes have questions in them", "list": "list my notes", "time": "what's the time in perth",
        "open": "open dentist", "new": "create a note: buy milk", "tools": "what tools do you have", "help": "what commands are there",
        "note": "create a note called Pack list: socks", "quick": "create a note: buy stamps", "checklist": "make a checklist called Packing: socks, shirts",
        "meeting": "start a meeting note called Standup", "remind": "remind me to call mum tomorrow at 9am", "board": "create a board called Trip",
        "map": "create a mind map called Trip", "doc": "start a document called Budget", "goal": "create a goal called Run 5k",
        "category": "create a category called Errands", "tag": "tag the dentist note with health", "link": "link the dentist note to the golf note",
        "idea": "create a note: a garden tagged idea", "template": "make a template called Weekly", "event": "add an event gym Friday at 3pm",
        "skill": "save a skill called Tidy that sorts my notes", "folder": "create a folder called Errands", "clip": "clip https://example.com",
        "journal": "open today's note", "daily": "open my journal", "dictate": "start dictation", "undo": "undo that", "sheet": "make a sheet called Budget",
        "copy": "copy this chat", "save": "save this chat",
    }
    assert set(words) == set(slash.COMMANDS), "a command with no sentence here, or a sentence for no command"
    lost = {}
    for name, said in words.items():
        text = []
        with client.stream("POST", "/chat/stream", json={"question": said, "use_tools": True}) as response:
            for line in response.iter_lines():
                if line.strip() and (event := json.loads(line)).get("type") == "answer":
                    text.append(event["delta"])
        answer = "".join(text)
        if any(miss in answer for miss in ("I found no mention", "don't mention", "couldn't find", "None of your notes mention", "Nothing comes up")):
            lost[name] = answer[:80]
    assert not lost
