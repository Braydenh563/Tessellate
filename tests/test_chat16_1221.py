"""Chat worker 16 (2020-12-21): closers, a question after a lead-in, no subject from a continuation."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer, composer_long, composer_smalltalk, intent

TODAY = date(2026, 12, 20)
NOTES = [
    {"id": 1, "content": "# Accounting exam\nAccounting exam is on 12 January at 9am.", "created_at": "2026-12-01T10:00:00", "tags": []},
    {"id": 2, "content": "# Marketing Principles\nMarketing Principles exam is on 14 January at 2pm.", "created_at": "2026-12-02T10:00:00", "tags": []},
]


def test_a_question_after_a_first_person_lead_in_is_a_question():
    """L-chat-949: answered from its last clause, not offered as a journal entry."""
    text = "i need to figure out what to study this week, what exams are coming up?"
    assert composer_long.read(text).question.startswith("what exams are coming up")
    answer = composer.compose(text, NOTES, today=TODAY)["text"]
    assert "journal entry" not in answer and "exam is on" in answer


@pytest.mark.parametrize("text", ["actually never mind", "oh never mind", "forget it", "scrap that", "ok cool ty"])
def test_closers_are_small_talk_never_a_search(text):
    assert intent.classify(text) == intent.SMALLTALK


@pytest.mark.parametrize("last", ["tell me more", "go on", "what else"])
def test_a_continuation_offers_no_subject(last):
    """L-chat-739: 'ok cool ty' after 'tell me more' offered 'more details on “more”'."""
    assert composer_smalltalk._talked_about(last) == ""


def test_a_typo_is_read_as_the_notebooks_word_before_an_article_split():
    """L-chat-747: 'acounting' is 'accounting' (three notes hold it), never 'a counting'."""
    from tessellate.ai import spelling

    assert spelling.fix("acounting", after="exam", before="the", known=frozenset({"accounting"}))[0] == "accounting"
    assert spelling.fix("abutton", after="to", before="the", known=frozenset({"accounting"}))[0] == "a button"
    text = composer.compose("wen is the acounting exam", NOTES, today=TODAY)["text"]
    assert "a counting" not in text and "Accounting exam is on 12 January" in text


def test_a_task_with_no_time_is_a_list_line_not_a_time_question():
    """L-chat-763: 'add a task: buy golf tees' asked 'What time should I remind you'."""
    from datetime import datetime

    from tessellate.ai import commands

    now = datetime(2026, 12, 20, 10, 0)
    plain = commands.parse("add a task: buy golf tees", now)
    assert plain.args["on_list"] == "buy golf tees" and not plain.args["time_given"]
    timed = commands.parse("add a task: buy golf tees tomorrow at 9", now)
    assert timed.args["time_given"] and "on_list" not in timed.args


def test_a_day_a_note_names_is_not_a_window_with_nothing_written():
    """L-chat-746: 'christmas day' with a note saying 'I have Christmas Day off' is not 'Nothing I found was written on'."""
    notes = [{"id": 3, "content": "# Schedule\nI have Christmas Day off.", "created_at": "2026-12-03T10:00:00", "tags": []}]
    for question in ("do I have christmas day off?", "what about christmas day"):
        text = composer.compose(question, notes, today=TODAY)["text"]
        assert "Christmas Day off" in text and "Nothing I found was written" not in text, text
    assert "Nothing I found was written" in composer.compose("anything on friday", notes, today=TODAY)["text"]


def test_a_noun_phrase_with_a_participle_is_not_a_diary_line():
    """L-chat-939: 'Accrued expenses are liabilities' became 'You accrued expenses are liabilities'."""
    from tessellate.ai import composer_digest_sentences as digest

    assert digest._second_person("Accrued expenses are liabilities") == "Accrued expenses are liabilities"
    assert digest._second_person("Went to the range") == "you went to the range"
    assert digest._second_person("Slept 5 hours, felt awful all day") == "you slept 5 hours and felt awful all day"


def test_a_past_distance_is_said_without_a_minus_sign():
    """L-chat-941: 'comes first, on 9 November, -41 days ago'."""
    from tessellate.ai import composer_figures

    assert composer_figures._ahead(date(2026, 11, 9), date(2026, 12, 20)) == "41 days ago"
    assert composer_figures._ahead(date(2026, 12, 21), TODAY) == "1 day away"
