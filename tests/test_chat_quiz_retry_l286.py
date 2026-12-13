"""Retry the ones you missed (L-chat-286, CHAT_PLAN decision 82).

A Chat quiz asks one question at a time, marks each answer and scores at the
end; when any were missed the finish offers "Retry the ones I missed", which
asks only those again (`· retry 2, 3` in the header names them in the
round's deck). Model or none: the quiz is the app's own flow either way."""
from __future__ import annotations

import re

from tessellate.ai import study
from tests import test_chat_quiz_route_l283 as route
from tests.test_chat_quiz_route_l283 import DATABASES, LECTURE

chat = route.chat  #: the fixture, model or none

ANSWERS = {c.q: c.a for c in study.cards(LECTURE) + study.cards(DATABASES)}


def _asked(text: str) -> str:
    """The question under the answer's last quiz header."""
    rest = text[[m.end() for m in re.finditer(r"\*\*Quiz on [^\n]+", text)][-1]:].lstrip("\n")
    return rest.split("\n\n", 1)[0].strip()


def _run(chat, replies, start="quiz me on lecture 5 with 3 questions", history=None):
    """Takes a quiz: each reply is "right" (the card's own answer) or a word
    said as is. Returns (history, the last answer, the questions asked)."""
    history = list(history or [])
    said = chat(start, history)["text"]
    asked = []
    question = start
    for reply in replies:
        history.append({"question": question, "answer": said})
        asked.append(_asked(said))
        question = ANSWERS[asked[-1]] if reply == "right" else reply
        said = chat(question, history)["text"]
    history.append({"question": question, "answer": said})
    return history, said, asked


def test_a_finish_with_misses_offers_a_retry(chat):
    history, said, _ = _run(chat, ["right", "skip", "skip"])
    assert "Quiz finished" in said and "you got 1 of 3" in said, said
    events = chat("Retry the ones I missed", history)
    assert "Counted your notes" not in events["said"] and "question 1 of 2" in events["text"], events["text"]


def test_the_retry_asks_only_the_missed_questions(chat):
    history, said, asked = _run(chat, ["right", "skip", "skip"])
    retry = chat("Retry the ones I missed", history)["text"]
    assert "question 1 of 2" in retry and "retry 2, 3" in retry, retry
    assert _asked(retry) == asked[1], (retry, asked)


def test_the_retry_runs_to_its_own_finish(chat):
    history, _, asked = _run(chat, ["right", "skip", "skip"])
    history2, said, asked2 = _run(chat, ["right", "skip"], start="Retry the ones I missed", history=history)
    assert asked2 == asked[1:], (asked2, asked)
    assert "Quiz finished" in said and "you got 1 of 2" in said, said


def test_the_finish_chip_names_the_retry(chat):
    history, said, _ = _run(chat, ["skip", "right", "skip"])
    finish = chat(history[-1]["question"], history[:-1])  # the finishing turn again, read for its chips
    assert "Retry the 2 I missed" in finish["said"], finish["said"][-600:]


def test_no_misses_no_retry(chat):
    history, said, _ = _run(chat, ["right", "right", "right"])
    assert "you got 3 of 3" in said, said
    assert "I missed" not in chat(history[-1]["question"], history[:-1])["said"]
    retry = chat("Retry the ones I missed", history)["text"]
    assert "question 1 of" not in retry and "none" in retry.lower(), retry
