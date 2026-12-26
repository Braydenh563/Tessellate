"""A follow-up with no thing of its own keeps the last frame's subject and notes (L-chat-938).

After "when is my mid sem", "what room?" answered another note's room and made "room" the subject; "where
is it?" opened the note; "what does it cover" led with the wrong sentence; "how much is that a month" found
nothing on "month"; "what did she ask me" led with the writer's own to-do; "which has fewer km" found
nothing on "fewer". Each is now read into its ask (`ai/ask_focus.py`) and answered from the framed note's
typed span, cited, with the frame kept; with a model up the answer is the same (CHAT_PLAN decision 75).

No model unless a test says so; the clock is fixed at Saturday 19 December 2026, 09:00.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from tessellate.ai import ask_focus
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_frame_1110 import _ask, _talk

NOW = datetime(2026, 12, 19, 9, 0)
NOTES = {
    "mid": "# Mid sem\n\nACC2100 mid sem exam is on 14 April at 2pm in the sports hall. It covers weeks 1 to 6. Bring a calculator.",
    "outline": "# ACC2100 unit outline\n\nLectures are on Mondays in lecture room S3. Assessment: mid sem 30%, group assignment 20%, final exam 50%.",
    "accruals": "# Lecture 5 accruals\n\nAccruals cover revenue earned but not yet received. Prepayments are the reverse.",
    "group": "# Group assignment\n\nGroup assignment for ACC2100 is due 2 May. Meet in room B12 on Thursdays.",
    "insurance": "# Car insurance\n\nCar insurance renewed with NRMA for 1,140 a year. Excess is 700.",
    "karen": "# Karen\n\nKaren is my manager at the cafe. Karen asked me to send the roster by Friday. Ask Karen two weeks ahead for leave.",
    "cars": "# Cars I looked at\n\nThe Mazda 3 has 82,000 km and costs 14,500. The Corolla has 61,000 km and costs 16,900.",
    "gym": "# Gym\n\nGym membership is 18 a week at Anytime Fitness.",
}


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture
def ids(session) -> dict[str, int]:
    made = {key: manager.create_entry(session, text).id for key, text in NOTES.items()}
    session.commit()
    return made


def _after(client, first: str, then: str) -> dict:
    """`then`, asked right after `first` with the history the page sends."""
    got = _ask(client, first, [])
    return _ask(client, then, [{"question": first, "answer": got["text"], "frame": got["frame"], "objects": got["titles"][:5]}])


def _lead(text: str) -> str:
    return text.strip().split("\n", 1)[0]


# --- the ask, read once ----------------------------------------------------------------------------


@pytest.mark.parametrize(("question", "kind", "focus"), [
    ("what room?", "where", ""),
    ("where is it?", "where", ""),
    ("and where?", "where", ""),
    ("which room is it in", "where", ""),
    ("how much is that a month", "per", "month"),
    ("how much is that per week", "per", "week"),
    ("what does it cover", "verb", "cover"),
    ("what did she ask me", "verb", "ask"),
    ("which has fewer km", "which", "km"),
    ("which is cheaper", "which", ""),
])
def test_a_follow_up_is_read_into_its_ask(question, kind, focus):
    ask = ask_focus.read(question, NOW)
    assert ask is not None and (ask.kind, ask.focus) == (kind, focus)


@pytest.mark.parametrize("question", ["where is the gym", "what is it about", "how much is that", "what should I bring", "what room is the group assignment in", "which note is longest"])
def test_a_sentence_with_its_own_thing_is_not_such_a_follow_up(question):
    assert ask_focus.read(question, NOW) is None


# --- answered from the framed note, the frame kept ---------------------------------------------------


@pytest.mark.parametrize("then", ["what room?", "where is it?", "which room is it in", "where?"])
def test_where_after_the_mid_sem_is_the_mid_sems_place(client, ids, then):
    got = _after(client, "when is my mid sem", then)
    assert _lead(got["text"]).startswith("The sports hall:") and f"(#/notes/{ids['mid']})" in got["text"], got["text"]
    assert "B12" not in got["text"] and "S3" not in got["text"]
    assert (got["frame"]["subject"], got["frame"]["note_ids"]) == ("mid sem", [ids["mid"]]), got["frame"]


def test_what_does_it_cover_leads_with_the_sentence_that_says(client, ids):
    got = _after(client, "when is my mid sem", "what does it cover")
    assert _lead(got["text"]).startswith("It covers weeks 1 to 6"), got["text"]
    assert got["frame"]["subject"] == "mid sem", got["frame"]


@pytest.mark.parametrize(("first", "then", "figure"), [
    ("how much is my car insurance", "how much is that a month", "That is 95 a month: 1,140 a year"),
    ("how much is the gym", "how much is that a month", "That is about 78 a month: 18 a week"),
    ("how much is the gym", "how much is that a week", "That is the figure as written: 18 a week"),
])
def test_an_amount_is_said_over_the_period_asked(client, ids, first, then, figure):
    got = _after(client, first, then)
    assert _lead(got["text"]).startswith(figure), got["text"]


def test_what_did_she_ask_me_is_what_she_asked(client, ids):
    got = _after(client, "who is Karen", "what did she ask me")
    assert _lead(got["text"]).startswith("Karen asked you to send the roster by Friday"), got["text"]
    assert got["frame"]["subject"] == "Karen", got["frame"]


@pytest.mark.parametrize(("then", "lead"), [
    ("which has fewer km", "The Corolla has fewer km: 61,000 km, against 82,000 km for the Mazda 3"),
    ("which has more km", "The Mazda 3 has more km: 82,000 km, against 61,000 km for the Corolla"),
    ("which is cheaper", "The Mazda 3 is cheaper: 14,500, against 16,900 for the Corolla"),
    ("which one costs more", "The Corolla costs more: 16,900, against 14,500 for the Mazda 3"),
])
def test_which_of_two_is_weighed_from_the_notes_figures(client, ids, then, lead):
    got = _after(client, "what cars did I look at", then)
    assert _lead(got["text"]).startswith(lead), got["text"]


def test_the_subject_holds_across_a_run_of_follow_ups(client, ids):
    said = _talk(client, ["when is my mid sem", "what room?", "where is it?", "what does it cover", "what should I bring"])
    assert [(s["frame"] or {}).get("note_ids") for s in said] == [[ids["mid"]]] * 5, [s["frame"] for s in said]
    assert [(s["frame"] or {}).get("subject") for s in said] == ["mid sem"] * 5, [s["frame"] for s in said]
    assert "calculator" in _lead(said[4]["text"]), said[4]["text"]


# --- the question word is never the subject ----------------------------------------------------------


def test_a_slot_the_framed_note_does_not_hold_is_not_found_in_another_note(client, ids):
    got = _after(client, "how much is my car insurance", "what room?")
    assert "B12" not in got["text"] and "S3" not in got["text"], got["text"]
    assert (got["frame"] or {}).get("subject") != "room", got["frame"]


def test_a_follow_up_that_names_its_own_thing_is_let_go(client, ids):
    got = _after(client, "when is my mid sem", "where is the group assignment")
    assert "B12" in got["text"], got["text"]


def test_a_binned_note_in_the_frame_is_not_read(client, session, ids):
    history = [{"question": "when is my mid sem", "answer": "On 14 April.", "frame": {"note_ids": [ids["mid"]], "subject": "mid sem"}}]
    manager.soft_delete_entry(session, manager.get_entry(session, ids["mid"]))
    assert ask_focus.said(session, "what room?", history, NOW) is None


# --- with a model up ---------------------------------------------------------------------------------


@pytest.mark.parametrize(("first", "then", "lead"), [
    ("when is my mid sem", "what room?", "The sports hall:"),
    ("how much is my car insurance", "how much is that a month", "That is 95 a month: 1,140 a year"),
    ("what cars did I look at", "which has fewer km", "The Corolla has fewer km"),
])
def test_with_a_model_up_the_answer_is_the_same(client, ids, fake_ollama, first, then, lead):
    history = [{"question": first, "answer": "x", "frame": {"note_ids": [ids[{"when": "mid", "how": "insurance", "what": "cars"}[first.split()[0]]]], "subject": "it"}}]
    got = _ask(client, then, history)
    assert _lead(got["text"]).startswith(lead), got["text"]


# --- with a model up, a follow-up the readers above do not answer (L-chat-961) ------------------------


def _fetched(client, question: str, history: list[dict]) -> tuple[list[int], dict | None]:
    """The note ids the turn handed the model, and the frame it was sent with."""
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    meta = next((e for e in events if e.get("type") == "meta"), {})
    return [r.get("id") for r in meta.get("raw_results") or []], next((e["frame"] for e in events if e.get("type") == "frame"), None)


@pytest.mark.parametrize(("key", "subject", "then"), [
    ("mid", "mid sem", "what time?"),
    ("mid", "mid sem", "is a calculator allowed?"),
    ("mid", "mid sem", "how long do I have?"),
    ("insurance", "car insurance", "what room?"),
])
def test_a_model_reads_a_follow_up_from_the_framed_note_alone(client, ids, fake_ollama, key, subject, then):
    frame = {"note_ids": [ids[key]], "subject": subject}
    fetched, kept = _fetched(client, then, [{"question": f"tell me about my {subject}", "answer": "x", "frame": frame}])
    assert fetched == [ids[key]], fetched
    assert (kept or {}).get("note_ids") == [ids[key]] and (kept or {}).get("subject") == subject, kept


def test_a_model_follow_up_that_names_its_own_thing_is_searched(client, ids, fake_ollama):
    history = [{"question": "when is my mid sem", "answer": "x", "frame": {"note_ids": [ids["mid"]], "subject": "mid sem"}}]
    fetched, kept = _fetched(client, "and the group assignment?", history)
    assert fetched[:1] == [ids["group"]] and ids["mid"] not in fetched, fetched
    assert (kept or {}).get("note_ids") != [ids["mid"]], kept
    fetched, _ = _fetched(client, "how much is my gym", history)
    assert fetched[:1] == [ids["gym"]], fetched
