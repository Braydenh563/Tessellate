"""The findings on second questions of the audits of 2026-12-22 (a1, b1, c1): a short one keeps the
thing the last answer showed. Each chain runs over `/chat/stream` with no model, echoing the frame
and the cited titles back as the page does; the sentence asserted is the note's own. Fixed clock."""

from __future__ import annotations

import json

import pytest

from tests import _seed_follow_1222 as base
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture
def chain(client, session, monkeypatch):
    pin_clock(monkeypatch, base.NOW)
    base.seed(session)

    def run(*questions: str) -> dict:
        history: list[dict] = []
        event: dict = {}
        for q in questions:
            event = _chat(client, q, history)
            frame = (event.get("frame") or [{}])[0].get("frame")
            titles = [str(r.get("content") or "").split("\n")[0].lstrip("# ")[:80] for m in event.get("meta", [])[-1:] for r in m.get("raw_results") or []]
            history.append({"question": q, "answer": event["text"], "objects": titles[:5], **({"frame": frame} if frame else {})})
        return event

    return run


@pytest.mark.parametrize(
    ("questions", "said"),
    [
        (("what's my sourdough recipe?", "how long is the bulk ferment", "and the oven temperature?"), "250 C"),
        (("what is project orion", "and the todo?"), "Write the migration plan"),
        (("project orion", "what's the deadline?", "and the to-do list?"), "Write the migration plan"),
        (("tell me about the Japan trip", "when do we leave?"), "3 to 17 April"),
        (("tell me about the Japan trip", "when do we get back?"), "3 to 17 April"),
        (("tell me about the Japan trip", "where are we staying?"), "Gion"),
        (("tell me about the Portugal trip", "how long is it?"), "4 nights Lisbon"),
        (("tell me about the Portugal trip", "how long is it?", "where are we staying?", "how much will it cost?"), "€2,400"),
        (("what is project orion", "who owns it?"), "Sam Lee"),
        (("what is project orion", "who owns it?", "when is the deadline?"), "26 February 2027"),
        (("what's the Harbor budget", "so how much is left?"), "$31,200 of $84,000"),
        (("who is my GP", "where does she work"), "Riverside Practice"),
        (("who serviced the boiler?", "how much did he charge?"), "£90"),
        (("how is my running going", "how far did I run"), "13 km"),
    ],
)
def test_a_short_follow_up_is_asked_of_what_the_last_answer_showed(chain, questions, said):
    text = chain(*questions)["text"]
    assert said in text, text


def test_tell_me_more_after_a_follow_up_is_about_the_question_it_stood_for(chain):
    said = chain("how is my running going", "how far did I run", "tell me more")["text"]
    assert "Harbor" not in said and "budget" not in said, said


def test_he_is_the_person_asked_about_last(chain):
    said = chain("who is Priya?", "when is her birthday?", "and Sam?", "what does he want from me?")["text"]
    assert "summary of Orion" in said and "status note" not in said, said


@pytest.mark.parametrize("asked", ["tell me about the second one", "what about the second one?", "the second one"])
def test_the_second_one_of_an_answer_that_named_one_says_so(chain, asked):
    #: Read aloud: "My last answer named one note, so there is no second one."
    said = chain("when does my passport expire", asked)["text"]
    assert "one note" in said and "Second Sleep" not in said and "midterm" not in said, said


def test_the_second_one_is_the_second_note_the_answer_used(chain):
    #: "who is Priya?" is answered from one note now, so the turn before is one that lays three out. The
    #: "Fridays" in the first of them was taken for a name, and "the second one" asked for it.
    said = chain("what do I know about Priya?", "tell me about the second one")["text"]
    assert "data migration" in said and "Second Sleep" not in said, said


def test_where_did_you_get_that_names_the_note_when_the_answer_did_not(chain):
    said = chain("when does my passport expire", "where did you get that?")["text"]
    assert "Passport expires 14 March 2027" in said, said


@pytest.mark.parametrize("asked", ["delete it", "delete that note", "bin that note"])
@pytest.mark.parametrize(("first", "title"), [("who is Sam", "Sam Lee"), ("tell me about the Japan trip", "Japan trip")])
def test_an_act_on_it_is_the_note_the_answer_led_with(chain, first, title, asked):
    event = chain(first, asked)
    assert event.get("act"), event["text"]
    assert title in event["text"], event["text"]


@pytest.mark.parametrize(
    ("questions", "text"),
    [
        (("what do I know about the boiler?", "who did it?", "remind me to call him next week"), "Call Dave"),
        (("who is Priya?", "remind me to email her tomorrow"), "Email Priya"),
        (("who is Sam Lee", "remind me to send him the summary on Monday"), "Send Sam Lee the summary"),
        (("who is Priya?", "remind me to buy her present on Friday"), "Buy Priya's present"),
    ],
)
def test_a_reminder_about_him_names_the_person(chain, questions, text):
    event = chain(*questions)
    assert event["act"][0]["steps"][0]["arguments"]["text"] == text, json.dumps(event["act"])


def test_a_reminder_with_nobody_named_keeps_the_words(chain):
    event = chain("when is rent due", "remind me to call him tomorrow")
    assert event["act"][0]["steps"][0]["arguments"]["text"] == "Call him"


@pytest.mark.parametrize(
    ("question", "said", "never"),
    [
        ("when is the Harbor launch and what's the budget?", "$84,000", "Flights 312"),
        ("where are we staying in Portugal and how much is the budget?", "€2,400", "$31,200"),
    ],
)
def test_the_second_half_of_a_question_keeps_the_first_halfs_subject(chain, question, said, never):
    text = chain(question)["text"]
    assert said in text and never not in text, text


@pytest.mark.parametrize("lead", ["any idea", "any chance you know", "do you happen to know", "have you any idea", "I don't suppose you know"])
def test_a_polite_lead_in_is_not_part_of_the_question(chain, lead):
    said = chain(f"{lead} when the MOT is?")["text"]
    assert "19 May 2027" in said and "No note mentions" not in said, said


@pytest.mark.parametrize("first", ["tell me about bread", "how do I make bread"])
def test_how_long_after_nothing_found_is_not_answered_from_another_note(chain, first):
    said = chain(first, "how long?")["text"]
    assert "Copenhagen" not in said and "bread" in said, said


@pytest.mark.parametrize("asked", ["what about the budget?", "and the owner?", "what's the deadline?"])
def test_a_property_the_note_does_not_hold_is_not_made_up(chain, asked):
    said = chain("who is my GP", asked)["text"]
    assert "$84,000" not in said and "Sam Lee" not in said, said


@pytest.mark.parametrize("asked", ["my tasks", "tasks", "what are my to-dos"])
def test_my_tasks_after_an_answer_are_the_apps_own(asked):
    from tessellate.ai import composer_dialogue

    assert composer_dialogue.composer_carry.carry(asked, "Project Orion", [(1, "- [ ] Write the migration plan")]) is None


@pytest.mark.parametrize("asked", ["what about the Japan budget?", "and the wedding budget?"])
def test_a_property_with_its_own_subject_is_not_the_framed_notes(asked):
    from tessellate.ai import composer_dialogue

    assert composer_dialogue.composer_carry.carry(asked, "Portugal trip", [(1, "Budget is €2,400 for two.")]) is None
