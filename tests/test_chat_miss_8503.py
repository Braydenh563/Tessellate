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
    #: The nearest thing it can do for this ask, in place of the same tour under every one (L-chat-8402).
    assert "I can put it on a list or remind you" in _said(ask("order me a pizza"))
    assert "I can also" in _said(ask("play some jazz"))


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


def test_a_search_that_matched_nothing_lists_no_source(client, session, ask):
    with client.stream("POST", "/chat/stream", json={"question": "find my dentist note", "history": []}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    said = [e for e in events if e.get("type") == "answer_final"][-1]["text"]
    tool = next(e for e in events if e.get("type") == "tool")
    assert said.startswith("Nothing matched") and tool["touched"] == [], (said, tool["touched"])


def test_open_a_note_that_is_not_there_names_no_other(client, session, ask):
    with client.stream("POST", "/chat/stream", json={"question": "open my dentist note", "history": []}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line]
    said = "".join(e.get("delta") or "" for e in events if e.get("type") == "answer")
    assert "Bus pass" not in said and "glaze" not in said and "kiln" not in said, said


def test_what_is_there_to_do_is_not_asked_of_the_last_note(client, session, ask):
    note = manager.create_entry(session, "The kiln repair is on 14 May.")
    session.commit()
    before = {"question": "when is the kiln repair", "answer": "The kiln repair is on 14 May.", "objects": ["The kiln repair is on 14 May"], "frame": {"note_ids": [note.id], "subject": "the kiln repair", "person": "", "ask": "when is the kiln repair", "dates": [], "window": [], "items": []}}
    for asked in ("what do I have to do", "what should I do next", "what's due today", "what have I promised"):
        with client.stream("POST", "/chat/stream", json={"question": asked, "use_tools": False, "history": [before]}) as response:
            metas = [e for e in (json.loads(line) for line in response.iter_lines() if line) if e.get("type") == "meta"]
        assert all(m["search_mode"] != "attached" for m in metas), asked


@pytest.mark.parametrize(("asked", "no"), [
    ("order me a pizza", "I can't place orders from here"), ("play some jazz", "not something this app can do"), ("book me a flight to Rome", "I can't book a flight from here"),
])
def test_what_the_app_cannot_do_is_told_no_plainly(ask, session, asked, no):
    """Understood, and not this app's to do: never "I did not catch that", and no note that says none of it."""
    manager.create_entry(session, "Fixed the guitar with Marta.")
    session.commit()
    events = ask(asked)
    said = _said(events)
    assert no in said and "guitar" not in said and "did not catch" not in said and said.count("I answer from your notes") == 1, said


@pytest.mark.parametrize("told", ["I sent the parcel to Lena", "I finished the glaze order", "I promised Lena the kiln key", "I called the vet"])
def test_a_thing_done_is_met_and_not_searched_for(ask, told):
    events = ask(told)
    assert _said(events).endswith("?") and _chips(events) == ["Save it as a note"] and "kiln takes" not in _said(events), _said(events)


def test_remember_i_is_kept_as_remember_that_i_is(client, ask):
    from tessellate.ai import commands_notes

    assert commands_notes._new_note("remember I owe Tom twenty pounds") == commands_notes._new_note("remember that I owe Tom twenty pounds") != None  # noqa: E711
    assert commands_notes._new_note("remember I went to Kyoto?") is None
