"""App tools and how-to in Chat and the Agent, no model (the owner, 2026-12-07).

"Run the skill" in the Agent got "You have two notes about run skill" and
"The app has a tool for that too. Open its Help topic for the steps."; the
owner: "if the app has a tool for smth can it offer it to me or help walk me
through app processes?? thats what the chat is for". A request that names an
app tool or process ("run the skill", "how do I run a skill", "walk me through
backing up my notes") is answered with the Guide's own steps for it and a
button that opens or runs the tool (`app_howto`); a vague one ("help me with
the app") names the closest tools, each a button. A how-to the notes hold
("how do I make banana bread") is still the notes'. Through the real
`/chat/stream`, no model, on a fixed clock.
"""

from __future__ import annotations

import json

import pytest

from tessellate.ai import app_howto
from tessellate.entry import manager
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(tmp_path))
    pin_clock(monkeypatch, SUITE_NOW)


def _seed(session) -> None:
    #: Notes that share the request's words, as the owner's did ("run", "skill").
    manager.create_entry(session, "# Skills\n\nI want to run a 5k and skill up in Python.", category_name="Goals")
    manager.create_entry(session, "# Running plan\n\nRun three times a week. Skill drills on Friday.", category_name="Health")
    manager.create_entry(session, "# Banana bread\n\nTo make banana bread, mash three bananas and bake at 180C for 50 minutes.", category_name="Recipes")
    session.commit()


def _ask(client, question: str, **extra) -> dict:
    events: dict[str, list] = {}
    with client.stream("POST", "/chat/stream", json={"question": question, **extra}) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    offers = [e["offer"] for e in events.get("offer", [])]
    #: The next-question chips may ride in `also` as an "ask" offer; the buttons are the opens.
    events["buttons"] = [o for offer in offers[-1:] for o in (offer, *offer.get("also", ())) if o.get("kind") == "open"]
    return events


def _drawn(events: dict) -> None:
    """Every button's label is a line of the answer: `digestOffer` draws it there."""
    lines = [p.strip() for p in events["text"].split("\n\n")]
    for button in events["buttons"]:
        assert button["label"] in lines, (button, events["text"])


@pytest.mark.parametrize("question", ["Run the skill", "run a skill", "how do I run a skill"])
@pytest.mark.parametrize("agent", [False, True])
def test_running_a_skill_is_walked_through_with_buttons_that_run_one(client, session, question, agent):
    _seed(session)
    events = _ask(client, question, **({"use_tools": True} if agent else {}))
    text = events["text"]
    assert "notes about run skill" not in text and "Open its Help topic" not in text, text
    assert "above the chat box" in text, text
    cited = [row for g in events.get("grounding", []) for row in g.get("sentences", [])]
    assert not cited, f"an app answer cites no note: {cited}"
    surfaces = [b["surface"] for b in events["buttons"]]
    assert "chat:run the Daily review skill" in surfaces, surfaces
    assert any(s.startswith(("reveal:", "settings:")) and "skills" in s for s in surfaces), surfaces
    _drawn(events)


def test_a_walk_through_of_a_process_gives_its_steps_and_opens_the_place(client, session):
    _seed(session)
    events = _ask(client, "walk me through backing up my notes")
    assert "Import & export" in events["text"], events["text"]
    assert "settings:data" in [b["surface"] for b in events["buttons"]], events["buttons"]
    _drawn(events)


def test_show_me_how_to_make_flashcards_is_the_study_help_not_a_refusal(client, session):
    _seed(session)
    events = _ask(client, "show me how to make flashcards")
    assert "cannot run that" not in events["text"], events["text"]
    assert "flashcards" in events["text"].lower(), events["text"]
    assert events["buttons"], events
    _drawn(events)


def test_a_vague_ask_names_the_closest_tools(client, session):
    _seed(session)
    events = _ask(client, "help me with the app")
    assert len(events["buttons"]) >= 3, events
    assert "I am not sure I can do that" not in events["text"], events["text"]
    _drawn(events)


@pytest.mark.parametrize("question", ["how do I make banana bread", "how do I run a 5k"])
def test_a_how_to_the_notes_hold_is_still_the_notes(client, session, question):
    _seed(session)
    events = _ask(client, question)
    assert events.get("grounding"), events["text"]
    assert not events["buttons"], events["buttons"]


def test_the_reading_of_a_request():
    assert app_howto.asked("Run the skill") == ("use", "skill")
    assert app_howto.asked("walk me through backing up my notes") == ("how", "backing up my notes")
    assert app_howto.asked("help me with the app") == ("vague", "")
    assert app_howto.asked("use the notes from last week to plan my essay") is None
    assert app_howto.asked("what did I write about running") is None
