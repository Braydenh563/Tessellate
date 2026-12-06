"""L-chat-339 (remainder): a link with no reason is still the link table's
answer, naming the words the two notes share; a diagram ask lists the .mmd
documents, not a note sentence that says "diagram"."""

from __future__ import annotations

import pytest

from tessellate.entry import manager, manager_links
from tessellate.repo import documents as documents_repo
from tests.test_composer_route_688 import _ask


def _gym(session):
    a = manager.create_entry(session, "# Gym routine\n\nWednesday: pull (deadlift, rows). Friday: squat and bench.")
    b = manager.create_entry(session, "# Gym progress\n\nYou train four days a week. Bench is at 70 kg, squat at 90.")
    manager_links.create_link(session, a, b)
    session.commit()


@pytest.mark.parametrize("said", ["why are the gym routine and gym progress linked", "why did I link gym routine to gym progress"])
def test_a_link_with_no_reason_names_the_shared_words(client, session, said):
    _gym(session)
    text = _ask(client, said, use_tools=False)["text"]
    assert text.startswith("You linked"), text
    assert "no reason" in text and "bench" in text and "squat" in text, text
    assert "Most recently" not in text, text


def _diagrams(session):
    manager.create_entry(session, "# Habits\n\nMake it obvious, attractive, easy and satisfying. UML diagram of the app.")
    documents_repo.create(session, title="App flow", content="flowchart TD\n A-->B", file_type="mmd")
    documents_repo.create(session, title="Release plan", content="gantt\n title Release", file_type="mmd")
    documents_repo.create(session, title="Essay", content="Words", file_type="md")
    session.commit()


@pytest.mark.parametrize("said", ["what diagrams do I have", "show me my diagrams", "list my diagrams", "show me the diagram", "which diagrams have I made?"])
def test_a_diagram_ask_lists_the_diagram_documents(client, session, said):
    _diagrams(session)
    text = _ask(client, said, use_tools=False)["text"]
    assert "App flow" in text and "Release plan" in text, text
    assert "Essay" not in text and "Make it obvious" not in text, text


@pytest.mark.parametrize("said", ["make a diagram of my gym routine", "draw a flowchart of my morning", "what is a diagram"])
def test_diagram_making_and_other_asks_are_left_alone(client, session, said):
    _diagrams(session)
    text = _ask(client, said, use_tools=False)["text"]
    assert not ("App flow" in text and "Release plan" in text), text


def test_with_a_model_the_same_diagram_list_is_facts(session):
    """Parity (CHAT_PLAN decision 75): `facts_events` hands the model the same list."""
    from datetime import datetime

    from tessellate.api import chat_extra

    _diagrams(session)
    events = chat_extra.facts_events(session, "what diagrams do I have", now=datetime(2026, 12, 6, 10, 0))
    said = "".join(e.get("delta", "") for e in events or [])
    assert "App flow" in said and "Release plan" in said, events


def test_no_diagrams_says_so(client, session):
    manager.create_entry(session, "# Habits\n\nUML diagram of the app.")
    session.commit()
    text = _ask(client, "what diagrams do I have", use_tools=False)["text"]
    assert "no diagrams yet" in text and "UML" not in text, text
