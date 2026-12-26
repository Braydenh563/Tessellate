"""A question can be as long as a paste: the composer plans over a bounded
prefix, so planning time does not grow with words x text length."""

from __future__ import annotations

from tests._clock import cpu_now, cpu_seconds
from tessellate.ai import composer, composer_intent


def test_planning_a_twenty_thousand_character_question_is_bounded():
    question = "the cat or " * 1800  # ~20,000 characters; 34 s before the cap
    started = cpu_now()
    planned = composer.plan(question)
    elapsed = cpu_now() - started
    assert planned.terms  # still planned, not refused
    assert elapsed < 5.0, f"planning took {elapsed:.1f}s"


def test_a_long_question_is_not_read_for_a_utility_word_by_word():
    """The route asked `kind_of` seven times a turn and each read 364 words
    against the utility vocabulary: 5 s of a 6 s turn."""
    from tessellate.ai import utilities

    question = "the cat or " * 1800
    started = cpu_now()
    assert utilities.kind_of(question[: composer_intent.PLAN_CHARS]) is None
    assert cpu_now() - started < 0.15
    started = cpu_now()
    for _ in range(7):
        utilities.kind_of(question[: composer_intent.PLAN_CHARS])
    assert cpu_now() - started < 0.05


def test_the_utility_reading_follows_the_web_search_setting(app_state):
    """`kind_of` is cached, and "search the web for sandwiches" reads as a
    question about the app only while web search is off."""
    from tessellate.ai import utilities

    question = "search the web for sandwiches"
    app_state.set_preference("web_search_enabled", False)
    off = utilities.kind_of(question)
    app_state.set_preference("web_search_enabled", True)
    assert utilities.kind_of(question) != off


def test_a_slipped_command_word_is_not_tried_all_the_way_down_a_paste():
    """Each try reads the whole text again: 1,200 of them a pass were 11 of the 17 s this answer took."""
    from tessellate.ai import question_noise

    tried = []
    question_noise.guided("pin the noe about the cat " * 60, lambda reading: tried.append(reading))
    longer = len(tried)
    question_noise.guided("pin the noe about the cat " * 600, lambda reading: tried.append(reading))
    assert 0 < longer == len(tried) - longer
    assert question_noise.guided("pin the dentist noe " + "and so on " * 200, lambda reading: "note" in reading)


def test_a_short_question_is_planned_over_all_of_it():
    assert composer.plan("what did I write about golf") == composer.plan("what did I write about golf"[: composer_intent.PLAN_CHARS])


def test_a_long_question_streams_an_answer_in_bounded_time(ai_client, session):
    import json

    from tessellate.entry import manager

    manager.create_entry(session, "The cat sat on the mat")
    session.commit()
    started = cpu_seconds()
    with ai_client.stream("POST", "/chat/stream", json={"question": "the cat or " * 1800, "answer_from": "notes"}) as response:
        assert response.status_code == 200
        kinds = [json.loads(line)["type"] for line in response.iter_lines() if line.strip()]
    assert "done" in kinds
    assert cpu_seconds() - started < 30.0  # over 100 s before the cap


def test_the_model_is_given_the_whole_question():
    from types import SimpleNamespace

    from tessellate.api import chat_request

    short = SimpleNamespace(question="plan this", full_question=None)
    long = SimpleNamespace(question="plan this", full_question="plan this and then some")
    assert chat_request._in_full(short) == "plan this"
    assert chat_request._in_full(long) == "plan this and then some"


def test_the_cap_is_a_prefix_not_a_refusal():
    tail = "x" * composer_intent.PLAN_CHARS + " golf"
    assert composer.plan(tail) == composer.plan(tail[: composer_intent.PLAN_CHARS])
