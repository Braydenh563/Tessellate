"""A message that lists its jobs is its own plan. A real 7B, asked to "Do three things: pin the Snowdon note, tag the
plumber note urgent, and make a note called Shopping", planned a shopping list: two jobs dropped, two invented, after
66 seconds. The jobs are read by the app; a list it cannot read cleanly still goes to the model."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import listed_jobs

FIRST = "First tag the dentist note health, then pin the plumber note, then remind me on Friday to call the plumber"
THREE = "Do three things: pin the Snowdon note, tag the plumber note urgent, and make a note called Shopping"


@pytest.mark.parametrize("question,jobs", [
    (FIRST, ["Tag the dentist note health", "Pin the plumber note", "Remind me on Friday to call the plumber"]),
    (THREE, ["Pin the Snowdon note", "Tag the plumber note urgent", "Make a note called Shopping"]),
    ("do 2 things: tag the trip note alps, snow, winter and pin the rent note", ["Tag the trip note alps, snow, winter", "Pin the rent note"]),
    ("First make a note saying buy milk and file taxes, then pin the rent note.", ["Make a note saying buy milk and file taxes", "Pin the rent note"]),
])
def test_the_jobs_are_the_persons_own_words(question, jobs):
    assert listed_jobs.read(question) == jobs


@pytest.mark.parametrize("question", [
    "Do three things: pin the Snowdon note and tag the plumber note urgent",  # says three, lists two
    "Do two things: make a note saying buy milk and file taxes, and pin the rent note",  # reads as three
    "First find the plumber note, then pin it",  # "it" needs the first job's result
    'First make a note "call Sam, then pin the board", then pin the rent note',  # a "then" inside quotes
    "First light, then make coffee: what did I write?",
    "Pin my dentist note",
    "",
])
def test_a_list_that_does_not_read_cleanly_is_the_models(question):
    assert listed_jobs.read(question) == []


def _events(client, question):
    with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": True}) as r:
        return [json.loads(line) for line in r.iter_lines() if line.strip()]


@pytest.mark.parametrize("question", [FIRST, THREE])
def test_the_plan_is_drawn_from_the_message_and_no_model_is_asked(ai_client, fake_ollama, app_state, monkeypatch, question):
    asked = []
    monkeypatch.setattr(fake_ollama, "chat_tools", lambda *a, **k: asked.append(a) or {"content": "done"})
    plan = next(e for e in _events(ai_client, question) if e["type"] == "run_plan")
    assert plan["steps"] == listed_jobs.read(question)
    assert not asked
