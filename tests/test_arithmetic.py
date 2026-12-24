"""The composer's sums (`ai/arithmetic.py`): our own bounded evaluator in
place of the vendored simpleeval (2026-10-10 triage, decision 1)."""

from __future__ import annotations

import pytest

from tessellate.ai import arithmetic, composer


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("What is 2 + 2?", "2 + 2 is 4."),
        ("what's 12 * (3 + 4)", "12 * (3 + 4) is 84."),
        ("calculate 10 / 4", "10 / 4 is 2.5."),
        ("What is -3 ** 2?", "-3 ** 2 is -9."),
        ("what is 17 % 5", "17 % 5 is 2."),
        ("What is 1500 x 3?", "1500 x 3 is 4,500."),
        ("what is 0.1 + 0.2", "0.1 + 0.2 is 0.3."),
        ("What is 2^10?", "2^10 is 1,024."),
    ],
)
def test_a_sum_is_worked_out_and_said_with_its_question(question, answer):
    result = composer.compose(question, [])
    assert result["text"] == answer
    #: A utility's computed sentence (CHAT_PLAN decision 41).
    assert result["shape"] == "utility"
    assert [p[0] for p in result["parts"]] == ["computed"]
    assert "".join(part[1] for part in result["parts"]) == result["text"]


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os').system('ls')",
        "(1).__class__",
        "abs(-2)",
        "2 ** 99999999",
        "9 ** 9 ** 9",
        "1 / 0",
        "10 ** 20 * 10",
        "1 < 2",
        "lambda: 1",
        "2",
        "",
        "1 +" * 40 + "1",
    ],
)
def test_anything_but_bounded_arithmetic_is_refused(text):
    with pytest.raises(arithmetic.NotArithmetic):
        arithmetic.evaluate(text)


@pytest.mark.parametrize(
    "question",
    ["What is the Harbor launch plan?", "What is 2 days before the launch?", "calculate my budget", "What is 42?"],
)
def test_a_question_that_is_not_only_a_sum_goes_to_the_notes(question):
    assert arithmetic.sum_in(question) is None


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("what is 1/0", "That divides by zero, which has no answer."),
        ("what is sqrt(16)", "The square root of 16 is 4."),
        ("what is 2^1000000", "That is too large for me to work out."),
        ("1 000 + 5", "1 000 + 5 is 1,005."),
        ("3.5e3 + 1", "3.5e3 + 1 is 3,501."),
    ],
)
def test_calculator_edge_cases_are_answered_not_sent_to_the_web(question, answer):
    """L-chat-2220: each fell through to a notes search or the web nudge."""
    result = composer.compose(question, [])
    assert result["shape"] == "utility"
    assert result["text"].startswith(answer)


@pytest.mark.parametrize(
    "question",
    ["make the board public", "make the dentist note private", "share the lisbon note", "forget the dentist", "delete my account"],
)
def test_act_lines_with_no_handler_say_so_not_unrelated_notes(question):
    """L-chat-2221: these answered with a notes search for 'dentist' or 'account'. "Make a board" has a
    place to open (L-chat-1112), so it is no refusal: test_slash_make_1112."""
    result = composer.compose(question, [])
    assert result["shape"] == "utility"
    assert result["text"].startswith("That is not something I can do from chat.")


@pytest.mark.parametrize("question", ["quién es alice", "¿dónde está mi pasaporte?", "wer ist Alice", "où est le passeport"])
def test_a_question_in_another_language_says_the_composer_reads_english_only(question):
    """L-chat-2226: it answered 'nothing in these notes about quién'."""
    result = composer.compose(question, [])
    assert result["shape"] == "utility"
    assert "English only" in result["text"]
