"""One question, one number (owner, 2026-12-22): Chat, with a model and without, says the count the Statistics page's
ask box says. The two call one reader (`stats_say.reply`); where Chat has a sentence of its own (the notes that mention
a word, the run of days, the whole notebook by tag) it has to hold the same figure."""

from __future__ import annotations

import pytest

from tests import _stats_notebook as nb
from tests._clock import pin_clock
from tests._stats_questions import ASKED, is_right, numbers

ALONE = [(question, want) for question, before, want in ASKED if not before]
#: A list of what there is, which Chat answers with the things themselves and no count leading.
SHOWN = frozenset(
    ("notes yesterday?", "notes from yesterday", "notes from yesterday on", "what did I write yesterday", "do I have notes on tomato", "what did I say about budget last week", "what is due today")
)
COUNTED = [(question, want) for question, want in ALONE if not want.refuse and want.n is not None and question not in SHOWN]
OTHERS = [question for question, want in ALONE if want.refuse]


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)
    session.commit()


@pytest.mark.parametrize(("question", "want"), COUNTED, ids=[q for q, _ in COUNTED])
def test_chat_with_no_model_says_the_ask_boxs_number(client, notebook, question, want):  # noqa: ARG001
    asked = client.post("/statistics/ask", json={"question": question}).json()
    said = client.post("/chat", json={"question": question}).json()["ai_response"]
    assert want.n in numbers(said), (said, asked["text"])
    assert want.n in numbers(asked["text"]), asked["text"]


def test_a_day_is_the_persons_day(client, notebook):  # noqa: ARG001
    """The two notes of yesterday, one written at 7 in the morning: a day counted from midnight UTC held one of them."""
    said = client.post("/chat", json={"question": "what did I write yesterday"}).json()["ai_response"]
    assert "two notes yesterday" in said
    assert all(name in said for name in ("Page 39", "Page 40"))


@pytest.mark.parametrize("question", OTHERS)
def test_chat_states_no_count_for_what_is_not_counted(client, notebook, question):  # noqa: ARG001
    """The reader refused: Chat goes on to look in the notes and does not say the refused number either."""
    from tessellate.ai import stats_say
    from tessellate.core import deps

    with deps.get_db().session() as session:
        assert stats_say.for_chat(question, session, nb.NOW) is None


@pytest.mark.parametrize("question", ["what do I know about the budget meeting", "what did I say about garden and work", "tell me about the budget meeting"])
def test_a_question_about_two_tags_is_not_one_against_the_other(client, notebook, question):  # noqa: ARG001
    """"What do I know about the japan trip", with a tag for each word, was answered "1 note tagged trip and 4 tagged
    japan. That is 3 fewer"."""
    from tessellate.ai import stats_say
    from tessellate.core import deps

    with deps.get_db().session() as session:
        assert stats_say.for_chat(question, session, nb.NOW) is None


@pytest.mark.parametrize("tools", [False, True], ids=["ask", "request"])
@pytest.mark.parametrize("question", ["how many reminders have I done", "how many pictures did I add this year", "how many notes did I write in June", "how many words did I write in 2025", "how many reminders did I finish in June"])
def test_the_model_is_handed_the_same_count(ai_client, fake_ollama, notebook, question, tools):  # noqa: ARG001
    """With a model up the sentence is its own, written from the count: it is handed the ask box's sentence."""
    asked = ai_client.post("/statistics/ask", json={"question": question}).json()
    with ai_client.stream("POST", "/chat/stream", json={"question": question, "use_tools": tools}) as reply:
        reply.read()
    told = "\n".join(str(message.get("content") or "") for call in fake_ollama.chat_calls for message in call)
    assert asked["text"].split(".")[0] in told, told[-600:]


def test_the_check_that_spares_chat_the_notebook_loses_no_answer(session, notebook, monkeypatch):  # noqa: ARG001
    """Every Chat question read every note's words to ask whether it was about counts (150 ms at 4,000 notes): its own
    words are asked first (`stats_read.asks_a_number`), and no answer may be lost by that."""
    from tessellate.ai import stats_read, stats_say

    kept = {question: stats_say.for_chat(question, session, nb.NOW) for question, _ in ALONE}
    assert not stats_read.asks_a_number("what do I know about running") and any(kept.values())
    monkeypatch.setattr(stats_read, "asks_a_number", lambda question: True)  # noqa: ARG005
    assert {question: stats_say.for_chat(question, session, nb.NOW) for question, _ in ALONE} == kept


def test_the_two_agree_on_what_is_right():
    assert len(COUNTED) > 60 and all(is_right("count", str(want.n), type(want)(want.n)) for _, want in COUNTED)
