"""L-chat-465 (the owner, 2026-12-12, model off): "social skill notes" was
answered "four notes about social skill", a "More loosely related to social
skill." fragment, a bare "This guide covers ...", a "You wrote “These help
...”" with nothing for "These" to point at, a second paragraph that counted
the linked note and then named it, and chips with a title's colon inside
the quotes (`What does “Ice Breakers:” say?`). Composer tests are the
boundary; the last two ask through the chat route."""

from __future__ import annotations

import json
import re
from datetime import date, datetime

import pytest

from tessellate.ai import composer_digest, realise
from tessellate.entry import manager, manager_links
from tests._clock import pin_clock

TODAY = date(2026, 12, 12)
GUIDE = ("# The Complete Social Skills Guide\n\nThis guide covers the full spectrum of initiating and sustaining genuine "
         "social connections. Start with open body language and a warm greeting.")
ICE = ("Ice Breakers:\n- Ask about the best thing that happened to them this week.\n- Make a light joke about the setting.\n\n"
       "These help ease tension and showcase your playful side.")
PICKUP = ("Here are some refined, non-corny pickup and conversation starters designed to sound witty without being overly "
          "cheesy.\n1. Is this seat taken?\n2. You look like you know the good coffee places around here.")
FOLLOW = ("Follow- Up Questions:\n\nAfter making an initial connection, ask follow-up questions that reflect genuine "
          "interest.\n- How did that go?\n- What happened next?")
FRIEND = "I had work today and a friend was sad so I stayed with her for a bit :("
#: (content, tags, written, links by id)
NOTES = [(GUIDE, ["conversation", "social skills"], "2026-07-22T10:00:00", [3]), (ICE, ["conversation"], "2026-07-23T10:00:00", []),
         (PICKUP, ["dating"], "2026-07-24T10:00:00", [1]), (FOLLOW, ["conversation"], "2026-07-25T10:00:00", []),
         (FRIEND, ["friends"], "2026-10-04T21:00:00", [])]
SCORES = (0.72, 0.66, 0.64, 0.62, 0.44)


def _notes() -> list[dict]:
    out = [{"id": n + 1, "content": c, "category": "Social connections", "tags": t, "created_at": w,
            "match_info": {"type": "semantic", "score": SCORES[n]}, "linked_to": links} for n, (c, t, w, links) in enumerate(NOTES)]
    out[0]["link_reasons"] = {3: "Both offer conversation starters"}
    return out


def _answer(question: str) -> dict:
    return composer_digest.answer(question, _notes(), today=TODAY)


@pytest.mark.parametrize("question", ["social skill notes", "social skills notes"])
def test_the_subject_is_said_in_the_number_the_notes_write_it(question):
    said = _answer(question)
    assert said["text"].startswith("You have four notes about social skills,"), said["text"]
    assert "social skill." not in said["text"] and "social skill," not in said["text"], said["text"]
    assert all("social skill?" not in chip for chip in said["next"]), said["next"]
    assert "What is the latest on social skills?" in said["next"], said["next"]


def test_a_typed_plural_is_kept_and_a_phrase_written_as_typed_is_too():
    from types import SimpleNamespace

    from tessellate.ai import composer_chip_subject

    views = [SimpleNamespace(title="", note=n) for n in _notes()]
    assert composer_chip_subject.numbered("social skill", views) == "social skills"
    assert composer_chip_subject.numbered("social skills", views) == "social skills"
    assert composer_chip_subject.numbered("conversation", views) == "conversation"
    assert composer_chip_subject.numbered("social skill", []) == "social skill"


def test_the_loosely_related_line_is_a_sentence():
    paragraphs = _answer("social skill notes")["text"].split("\n\n")
    # The loose group's line is a heading over its notes since L-chat-490 (was the L-chat-465 sentence).
    heading = "One more note touches on social skills only loosely:"
    assert heading in paragraphs and paragraphs.index(heading) < len(paragraphs) - 1, paragraphs
    assert not any(p.startswith("More ") for p in paragraphs), paragraphs


def test_a_note_speaking_of_itself_is_named():
    text = _answer("social skill notes")["text"]
    assert "Your Complete Social Skills Guide covers the full spectrum" in text, text
    assert "This guide" not in text, text


def test_a_quote_that_points_back_is_said_in_its_note():
    text = _answer("social skill notes")["text"]
    assert "In your Ice Breakers note, you wrote “These help ease tension and showcase your playful side”." in text, text
    assert "\nYou wrote “These" not in text and not text.startswith("You wrote “These"), text


def test_the_group_line_says_each_thing_once():
    second = _answer("social skill notes")["text"].split("\n\n")[1]
    assert second.count(".") <= 2 + second.count("…"), second
    assert "linked to them" not in second and "conversation notes share #conversation" not in second, second
    assert "three of your notes share #conversation" in second, second


@pytest.mark.parametrize("name, quoted", [
    ("Ice Breakers:", "“Ice Breakers”"),
    ("”The Complete Social Skills Guide“", "“The Complete Social Skills Guide”"),
    ('"Plan"', "“Plan”"),
    ("Bob's  list", "“Bob's list”"),
])
def test_a_name_in_quotes_is_paired_and_has_no_colon(name, quoted):
    assert realise.in_quotes(name) == quoted


# --- through the chat route ------------------------------------------------------


@pytest.fixture
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 12, 12, 0))
    made = []
    for content, tags, when, _links in NOTES:
        entry = manager.create_entry(session, content, "Social connections", tags)
        entry.created_at = datetime.fromisoformat(when)
        made.append(entry)
    session.commit()
    manager_links.create_link(session, made[0], made[2], reason="Both offer conversation starters")
    session.commit()
    return made


def _ask(client, question: str) -> dict:
    events: dict[str, list] = {}
    body = {"question": question, "answer_from": "notes", "notes_only": True, "use_tools": False}
    with client.stream("POST", "/chat/stream", json=body) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e["delta"] for e in events.get("answer", []))
    return events


def _chips(events: dict) -> list[str]:
    found = []

    def walk(value):
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, dict):
            for key, inner in value.items():
                if key in ("asks", "next", "followups", "chips", "label", "suggestions"):
                    walk(inner)
                elif isinstance(inner, (dict, list)):
                    walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    for kind, items in events.items():
        if kind == "grounding":
            walk([e.get("next") or [] for e in items])
        elif kind not in ("answer", "text"):
            walk(items)
    return found


_PAIRED = re.compile(r"^[^“”]*(?:“[^“”]+”[^“”]*)*$")


@pytest.mark.parametrize("question", ["social skill notes", "what about ice breakers"])
def test_every_quote_in_the_answer_and_chips_pairs(client, notebook, question):
    events = _ask(client, question)
    chips = _chips(events)
    assert any(c.startswith(("Open “", "What does “")) for c in chips), chips
    for said in [events["text"], *chips]:
        assert _PAIRED.match(said), said
        assert ":”" not in said, said
