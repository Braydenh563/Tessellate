"""What the act reader makes of a sentence that holds more than one act's words (the agent's jobs, 2026-12-26).

"Find the note about the invoice and pin it" was a search for "invoice and pin it", "Open note 9999. If it is not
there, tell me what the plumber note says" looked for a note of that whole name, and "both shopping notes" for the word
"both". Each ended the turn before a model, or the notes, saw it.
"""

from __future__ import annotations

import importlib
from datetime import datetime

import pytest

from tessellate.ai import commands, two_acts
from tessellate.core import deps
from tessellate.entry import manager

importlib.import_module("tessellate.ai.acts")  # sets the reader's runners

NOW = datetime(2026, 12, 26, 12)


def _read(text: str) -> dict | None:
    return commands.read_typed(text, NOW)


@pytest.mark.parametrize(
    ("said", "plain"),
    [
        ("Find the note about the invoice and pin it", "pin the note about the invoice"),
        ("find my boiler note and delete it", "delete my boiler note"),
        ("look for the note about boots, then archive it", "archive the note about boots"),
        ("find the recipe note and tag it with dinner", "tag the recipe note with dinner"),
        ("search for my rent note and rename it to Flat", "rename my rent note to Flat"),
        ("delete both shopping notes", "delete the shopping notes"),
        ("delete both of my shopping notes", "delete my shopping notes"),
        ("delete my two shopping notes", "delete my shopping notes"),
        ("tag both my trip notes with hiking", "tag my trip notes with hiking"),
        ("Throw away both shopping notes, I have been to the shops", "delete the shopping notes"),
        ("delete the plumber note, he has paid", "delete the plumber note"),
        ("pin the plumber note, it's urgent", "pin the plumber note"),
    ],
)
def test_the_act_is_read_out_of_the_sentence(said, plain):
    assert _read(plain) is not None
    #: The number said is kept beside the reading (`set_limits.counted`), for the card to be checked against.
    assert {k: v for k, v in _read(said).items() if k != "counted"} == _read(plain)


@pytest.mark.parametrize(
    "said",
    [
        "Open note 9999. If it is not there, tell me what the plumber note says",
        "Search my notes for 'Pen y Pas' and tell me when I start",
        "find my rent note and tell me how much it is",
        "find the note about the race and explain the plan",
        "open my trip note, what time do I start",
    ],
)
def test_a_look_up_that_asks_for_more_is_not_only_a_look_up(said):
    assert _read(said) is None


@pytest.mark.parametrize(
    ("said", "about"),
    [
        ("find my notes about bread and butter", "bread and butter"),
        ("find the note about Mr. Jones", "Mr. Jones"),
        ("search my notes for show and tell", "show and tell"),
        ("find notes about pin and needle", "pin and needle"),
        ("delete the two towers note", "two towers"),
        ("delete the note about both sides", "both sides"),
        ("find notes about rest, ice and compression", "rest, ice and compression"),
    ],
)
def test_a_name_with_those_words_in_it_stays_whole(said, about):
    assert (_read(said) or {}).get("about") == about


def test_both_puts_both_notes_on_one_card(app_state, fake_embeddings):
    with deps.get_db().session() as session:
        for text in ("Shopping for the kitchen: oat milk", "Shopping for the shed: wood screws", "Trip budget: 120 pounds"):
            manager.create_entry(session, text, "Misc", [])
        card = commands.plan(session, _read("Throw away both shopping notes, I have been to the shops"))["card"]
        assert len(card["steps"]) == 2 and {s["name"] for s in card["steps"]} == {"delete_note"}


# --- a read that names no real category says where the notes are ---


def _tool(name: str, **args) -> dict:
    from tessellate.ai import tools

    with deps.get_db().session() as session:
        for number, text in enumerate(("Newsletter from the allotment club: seed swap on 4 April", "Trip budget: 120 pounds")):
            manager.create_entry(session, text, ("Home", "Travel")[number], [])
        for number in range(45):
            manager.create_entry(session, f"Filler thought number {number}", "Misc", [])
        return tools.execute_tool(session, name, args)


@pytest.mark.parametrize("name", ["summarize_notes", "list_notes"])
def test_a_category_that_is_not_one_gives_the_notes_that_say_it(app_state, fake_embeddings, name):
    got = _tool(name, category="allotment")
    rows = got["notes"] or got["notes_that_mention_it"]
    assert ["seed swap" in str(row) for row in rows] == [True]
    assert "no category called “allotment”" in got["note_to_model"]


def test_a_category_is_summed_up_however_old_its_notes_are(app_state, fake_embeddings):
    """The forty newest were taken first and the category looked for among them."""
    assert _tool("summarize_notes", category="travel")["count"] == 1


def test_a_look_up_and_its_act_are_one_thing_not_two():
    """Chat reads two acts apart before it reads one: read as one, the pin was reported as never made."""
    assert two_acts.split("Find the note about the invoice and pin it") is None
    assert two_acts.split("find the invoice note and pin the boiler note") is not None
    assert two_acts.split("pin the dentist note and delete the boiler note") is not None


def test_a_category_with_nothing_to_show_points_at_the_request_not_at_every_note(app_state, fake_embeddings):
    """The model read "Call list_notes without `category`" out as its answer, with the note it was asked for in hand."""
    got = _tool("list_notes", category="recipes")
    assert "search_notes" in got["note_to_model"] and "list_notes" not in got["note_to_model"]
