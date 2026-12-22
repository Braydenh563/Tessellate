"""L-chat-856: slash commands that make things, each the plain sentence in disguise.

The owner, 2026-10-12: "/ commands that make new objects, each also reachable by natural
language". A making command has no path of its own: the turn reads it as its sentence,
so the act card, the Confirm step and the wording are the ones the sentence gets.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import help_page, slash, slash_make, slash_table
from tessellate.entry import manager
from tessellate.core.database import Entry

NOW = datetime(2026, 10, 17, 12, 0)

PAIRS = [
    ("/note Pack list: socks, shirts", "create a note called Pack list: socks, shirts"),
    ("/quick buy stamps", "create a note: buy stamps"),
    ("/checklist Packing: socks, shirts", "make a checklist called Packing: socks, shirts"),
    ("/meeting Standup", "start a meeting note called Standup"),
    ("/remind call mum tomorrow at 9am", "remind me to call mum tomorrow at 9am"),
    ("/remind me to call mum tomorrow at 9am", "remind me to call mum tomorrow at 9am"),
    ("/board Trip", "create a board called Trip"),
    ("/map Trip", "create a mind map called Trip"),
    ("/goal Run 5k", "create a goal called Run 5k"),
    ("/category Errands", "create a category called Errands"),
    ("/tag dentist health", "tag the dentist note with health"),
    ("/tag dentist #health", "tag the dentist note with health"),
    ("/link dentist to haircut", "link the dentist note to the haircut note"),
    ("/doc Budget", "start a document called Budget"),
]


@pytest.fixture()
def notebook(session):
    manager.create_entry(session, "# Dentist\n\nBooked for Tuesday at 3pm.")
    manager.create_entry(session, "# Haircut\n\nVisit on Friday at 10am.")
    session.commit()
    return session


def _turn(client, question: str) -> tuple[str, list[dict]]:
    text, acts = [], []
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                if event.get("type") == "answer":
                    text.append(event["delta"])
                if event.get("type") == "act":
                    acts.append(event)
    return "".join(text), acts


def _what(act: dict) -> str:
    """The act's own words, without the varied lead-in and its per-turn id."""
    return json.dumps({k: v for k, v in act.items() if k != "consent_id"}, sort_keys=True)


@pytest.mark.parametrize(("typed", "sentence"), PAIRS)
def test_the_command_is_its_sentence(typed, sentence):
    assert slash.spoken(typed) == sentence


@pytest.mark.parametrize(("typed", "sentence"), [pair for pair in PAIRS if not pair[0].startswith("/doc")])
def test_the_command_lines_up_the_act_its_sentence_does_and_writes_nothing(client, notebook, typed, sentence):
    before = notebook.query(Entry).count()
    _, typed_acts = _turn(client, typed)
    _, said_acts = _turn(client, sentence)
    assert len(typed_acts) == 1 and len(said_acts) == 1, (typed_acts, said_acts)
    assert _what(typed_acts[0]) == _what(said_acts[0])
    notebook.expire_all()
    assert notebook.query(Entry).count() == before, "made before Confirm"


def test_a_document_with_no_model_says_so_the_same_both_ways(client, notebook):
    #: L-chat-1112 moved the intent: a blank document starts with no model (the page asks its title), not "needs a model".
    typed, sentence = _turn(client, "/doc Budget"), _turn(client, "start a document called Budget")
    assert typed == sentence and "Budget" in typed[0] and "needs a model" not in typed[0]


def test_every_making_command_guides_when_bare_or_unreadable(notebook):
    for name in slash_table.MAKE:
        said = slash.answer(notebook, f"/{name}", NOW, typed_only=True)
        assert said == slash_make.GUIDE[name] and said.startswith("Say "), (name, said)
    assert slash.answer(notebook, "/tag dentist", NOW, typed_only=True) == slash_make.GUIDE["tag"]
    assert slash.answer(notebook, "/link dentist", NOW, typed_only=True) == slash_make.GUIDE["link"]
    assert slash.answer(notebook, "/checklist Packing", NOW, typed_only=True) == slash_make.GUIDE["checklist"]


def test_the_registry_the_menu_and_the_guide_hold_the_same_twelve(client):
    assert set(slash_table.MAKE) == set(slash_make.SAID) == set(slash_make.GUIDE)
    assert set(slash_table.MAKE) <= set(slash.COMMANDS)
    rows = {row["name"] for row in client.get("/chat/commands").json()["commands"]}
    assert set(slash_table.MAKE) <= rows
    body = help_page.flat(slash_table.make_topic()["body"])
    assert all(f"/{name} " in body for name in slash_table.MAKE) and len(body) < 1900


def test_guides_follow_the_copy_rules():
    for line in slash_make.GUIDE.values():
        assert "!" not in line and "\u2014" not in line and line[0].isupper()
