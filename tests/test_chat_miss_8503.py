"""L-chat-8503: a reply that found nothing says so and stops: no stock line, no sources, no next question that fits nothing.
Fake transport, no model; the notes are invented."""

from __future__ import annotations

import json

import pytest

from tessellate.api import chat_service
from tessellate.entry import manager

GENERIC = {"What did I write this week?", "Notebook statistics", "What can you do?"}


@pytest.fixture
def ask(client, session, monkeypatch):
    monkeypatch.setattr(chat_service, "_meaning_off", lambda: True)
    for body in ("The kiln takes nine hours to cool.", "Ordered glaze for the studio.", "Bus pass renews in March."):
        manager.create_entry(session, body)
    session.commit()

    def turn(question: str) -> list[dict]:
        with client.stream("POST", "/chat/stream", json={"question": question, "use_tools": False, "history": []}) as response:
            return [json.loads(line) for line in response.iter_lines() if line]

    return turn


def _said(events):
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


def _chips(events):
    return [a for e in events if e.get("type") == "offer" for a in (e.get("offer") or {}).get("asks") or []]


@pytest.mark.parametrize(("question", "about"), [("how do I feel about winter", "winter"), ("what have I written about falconry", "falconry"), ("who is Zed", "Zed")])
def test_a_miss_is_one_short_reply_with_the_chip_that_fits_it(ask, question, about):
    events = ask(question)
    said = _said(events)
    assert about in said
    assert "meaning is off" not in said and "I answer from your notes" not in said and "\n" not in said.strip(), said
    chips = _chips(events)
    assert chips[0] == f"Make a note about {about}" and not GENERIC & set(chips) and not any("in the app" in c for c in chips), chips
    rows = [e for e in events if e.get("type") == "meta"][-1].get("raw_results")
    assert not rows and not [e for e in events if e.get("type") == "grounding"], "nothing found shows no sources"


def test_why_still_says_the_search_read_words_only(ask):
    why = [line["text"] for e in ask("how do I feel about winter") if e.get("type") == "why" for line in e["lines"]]
    assert any("nothing matched" in line and "search by meaning is off" in line for line in why), why


def test_what_the_app_can_do_is_said_under_an_act_it_has_no_tool_for(ask):
    assert "I can also" in _said(ask("order me a pizza"))


def test_three_points_asked_for_are_three_when_the_notes_hold_them(ask, session):
    for body in ("# Allotment\n\nPotatoes in bed one, beans in bed two.", "The allotment rent is 45 a year.", "The allotment shed needs a new lock."):
        manager.create_entry(session, body)
    session.commit()
    for question in ("summarise the allotment in 3 bullets", "summarise allotment in 3 bullets"):
        said = _said(ask(question))
        assert said.count("\n- ") == 3 and "three points" in said, said


def test_a_name_that_opens_a_week_summary_keeps_its_capital():
    from tessellate.ai import composer_happened

    assert composer_happened._said("Priya's birthday is 14 May.").startswith("Priya's")


def test_a_question_about_the_app_offers_no_note_about_its_words(ask, session):
    manager.create_entry(session, "The allotment rent is 45 a year.")
    session.commit()
    assert not any("Make a note about" in chip for e in ask("undo") for chip in (e.get("offer") or {}).get("asks") or [])
