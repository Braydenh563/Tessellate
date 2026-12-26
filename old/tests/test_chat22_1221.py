"""Chat worker 22 (2026-12-21): sign-offs, yes/no asks, a pronoun lead and name casing, past and written dates."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer, composer_figures, composer_ood, composer_smalltalk, composer_subject, composer_talk, intent

TODAY = date(2026, 12, 20)


def _note(i, content):
    return {"id": i, "content": content, "created_at": "2026-12-02T10:00:00", "tags": []}


NOTES = [
    _note(1, "# Christmas\nI have Christmas Day off."),
    _note(2, "# Mid sem\nMid sem is on 14 December at 10am."),
    _note(3, "# Golf\nStarted playing golf in March."),
    _note(4, "# Jess\nHer birthday party is 19 December at 7pm."),
    _note(5, "# Atomic Habits\nJames Clear wrote Atomic Habits."),
    _note(6, "# Reading\nJames clear comes up once in the book list."),
    _note(7, "# Football\nWatching the world cup final with Sam on Sunday. Argentina played France."),
    _note(8, "# Stats exam\nStats exam is 11 January at 2pm."),
]


def _say(question):
    return composer.compose(question, NOTES, today=TODAY)["text"]


# --- L-chat-739 --------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["idk", "I dunno", "not sure", "i don't know"])
def test_idk_is_small_talk_with_its_own_line_and_no_offer(text):
    """'idk' answered 'Good. Anything else?' and, after an answer, offered more on its subject."""
    assert intent.classify(text) == intent.SMALLTALK
    assert composer_smalltalk.social_kind(text) == "unsure"
    said = composer_smalltalk.social(text, intent.SMALLTALK, last_question="what is on christmas")
    assert said in composer_smalltalk.SOCIAL["unsure"] and "“" not in said


@pytest.mark.parametrize("offer", ["Noted. Want to see the rest on “christmas”?", "Okay. Say “tell me more” for more on “christmas”."])
def test_a_yes_after_a_next_step_offer_runs_it(offer):
    assert composer_smalltalk.offered_subject(offer) == "christmas"
    assert composer_talk.accepted_offer("yes", [{"question": "x", "answer": offer}]) == "tell me more about christmas"


def test_a_yes_after_a_plain_answer_runs_nothing():
    assert composer_talk.accepted_offer("yes", [{"question": "x", "answer": "You have Christmas Day off."}]) is None
    assert composer_smalltalk.offered_subject("Hello there.") == ""


# --- L-chat-746 --------------------------------------------------------------------------------


@pytest.mark.parametrize("question", ["am I working on christmas day?", "am I free on christmas day?", "do I work on christmas day"])
def test_a_yes_no_ask_is_answered_from_the_day_it_names(question):
    """The predicate ('working') is the person's word; the note says 'off'. It quotes the note, never 'no mention of working'."""
    text = _say(question)
    assert "Christmas Day off" in text and "don't mention" not in text


def test_a_world_fact_with_a_year_is_out_of_domain_even_beside_a_note_that_names_the_cup():
    text = _say("who won the world cup in 2022")
    assert text.startswith("Nothing in these notes answers that") and "other items" not in text
    assert composer.compose("who won the world cup in 2022", NOTES, today=TODAY)["out_of_domain"] == "world"


def test_a_who_did_with_a_year_the_notes_hold_is_still_answered():
    notes = [_note(1, "# Cup\nBrazil won the world cup in 1994 and I watched it with Dad.")]
    assert "out_of_domain" not in composer.compose("who won the world cup in 1994", notes, today=TODAY)
    assert composer_ood._verb_unsaid.__name__  # the helper stays


# --- L-chat-939 --------------------------------------------------------------------------------


def test_a_sentence_that_opens_on_her_is_given_the_notes_title_as_who():
    assert composer_subject.with_antecedent("Her birthday party is 19 December at 7pm.", "Jess") == "Jess: Her birthday party is 19 December at 7pm."
    assert composer_subject.with_antecedent("Hershey is a town.", "Trip") == "Hershey is a town."
    assert composer_subject.with_antecedent("Her party.", "") == "Her party."
    assert "Jess: Her birthday party is 19 December" in _say("what does it say about jess")


def test_a_lower_case_name_is_said_as_the_notes_write_it():
    assert "“James Clear”" in _say("what do I know about james clear")


# --- L-chat-941 --------------------------------------------------------------------------------


def test_a_past_event_says_how_long_ago():
    assert "Mid sem is on 14 December at 10am. That was 6 days ago." in _say("when is my mid sem")
    assert "That was" not in _say("when is the stats exam")


def test_when_did_i_start_x_answers_from_the_note_that_says_it():
    text = _say("when did I start golf")
    assert "started playing golf in March" in text and "was written on" not in text


def test_the_figures_name_a_title_less_note_by_its_noun_phrase_and_say_past_as_was(session):
    from tessellate.entry import manager

    exam = manager.create_entry(session, "Stats exam is 11 January at 2pm, Caulfield campus, building H.")
    assert composer_figures._name_of(exam) == "Stats exam"
    assert composer_figures._is_or_was("Stats exam", date(2027, 1, 11), TODAY) == "Stats exam is 22 days away"
    assert composer_figures._is_or_was("Mid sem", date(2026, 12, 14), TODAY) == "Mid sem was 6 days ago"
    assert composer_figures._says_day(exam.content, date(2027, 1, 11))
    assert not composer_figures._says_day(exam.content, date(2026, 12, 2))
