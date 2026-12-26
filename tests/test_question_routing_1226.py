"""With a model on, whose question is it (L-chat-7738, L-chat-7740).

Two notebooks invented by someone who had not seen the patterns: questions a note answers, questions about the person's own
life that no note answers, questions anyone could teach, and follow-ons that name nothing. A question about the person's life
must reach their notes and is never answered as general knowledge; a floor per kind holds the counts measured on 2026-12-26.
"""

import json
from pathlib import Path

import pytest

from tessellate.ai import composer_advice, general_ask
from tessellate.ai.particular import asks_one_thing
from tessellate.core.database import Entry
from tests.test_chat_quiz_route_l283 import _chat

_SETS = {n: json.loads((Path(__file__).parent / "fixtures" / "routing" / f"set_{n}.json").read_text(encoding="utf-8")) for n in (1, 2)}
_TAUGHT = "general knowledge from the model"


def _wrong(questions, general: bool) -> list[str]:
    return [q for q in questions if general_ask.is_general(q) != general]


@pytest.mark.parametrize(("n", "own", "missing", "general"), [(1, 0, 0, 0), (2, 7, 0, 3)])
def test_each_kind_of_question_goes_the_right_way(n, own, missing, general):
    held = _SETS[n]
    assert len(_wrong([x["q"] for x in held["own"]], False)) <= own, _wrong([x["q"] for x in held["own"]], False)
    assert len(_wrong(held["own_missing"], False)) <= missing, _wrong(held["own_missing"], False)
    assert len(_wrong(held["general"], True)) <= general, _wrong(held["general"], True)


@pytest.mark.parametrize("question", [
    "why cannot Nia eat shellfish", "what is the name of Tom's sister", "compare the two quotes", "when is Farah visiting",
    "what is the new boiler code", "how much did the plumber charge",
])
def test_a_question_about_one_thing_of_theirs(question):
    assert asks_one_thing(question)
    assert not general_ask.is_general(question)


@pytest.mark.parametrize("question", [
    "what year did the berlin wall fall", "write me a haiku about rain", "how long can leftovers stay in the fridge",
    "tips for sleeping after a night shift", "definition of serendipity", "what happened in 1066",
])
def test_a_question_anyone_could_teach(question):
    assert general_ask.is_general(question)


@pytest.mark.parametrize("n", [1, 2])
def test_through_the_chat_the_notes_reach_the_model_and_nothing_personal_is_taught(n, ai_client, fake_ollama, session):
    held = _SETS[n]
    session.add_all([Entry(content=text) for text in held["notes"]])
    session.commit()

    def ask(question: str, history: list | None = None) -> tuple[str, str]:
        rounds, calls = len(fake_ollama.tool_rounds), len(fake_ollama.chat_calls)
        text = _chat(ai_client, question, history or [])["text"]
        sent = fake_ollama.tool_rounds[rounds:] + fake_ollama.chat_calls[calls:]
        return text, "\n".join(str(m.get("content")) for messages in sent for m in messages)

    def reached(note: int, text: str, sent: str) -> bool:
        return held["notes"][note][:40] in sent + text

    #: Every third question: the whole set takes a minute, and the routing of all of them is counted above.
    asked = held["own"][::3]
    lost = [x["q"] for x in asked if not reached(x["note"], *ask(x["q"]))]
    assert len(lost) <= 3, lost
    assert [q for q in held["own_missing"][::3] if _TAUGHT in ask(q)[0]] == []
    followed = [x["then"] for x in held["follow"][::2] if not reached(x["note"], *ask(x["then"], [{"question": x["first"], "answer": ask(x["first"])[0]}]))]
    assert len(followed) <= 2, followed


def test_a_lower_case_pet_and_a_polite_lead_reach_the_notes_and_1066_does_not(ai_client, fake_ollama, session):
    session.add_all([Entry(content=text) for text in _SETS[2]["notes"]])
    session.commit()

    def sent_for(question: str) -> str:
        fake_ollama.tool_rounds.clear(), fake_ollama.chat_calls.clear()
        text = _chat(ai_client, question, [])["text"]
        return text + "\n".join(str(m.get("content")) for messages in fake_ollama.tool_rounds + fake_ollama.chat_calls for m in messages)

    assert "6.8 kg" in sent_for("how heavy is biscuit")
    assert "£22 an hour" in sent_for("can you remind me how much Joana charges")
    assert "Made the note" not in sent_for("what happened in 1066")


def test_a_month_the_question_names_finds_the_note_that_says_it(ai_client, fake_ollama, session):
    session.add(Entry(content="Spare key is with Mrs Adeyemi at number 12. She is away most of August."))
    session.add(Entry(content="Bread oven runs hot, so 210 rather than 230."))
    session.commit()
    _chat(ai_client, "is mrs adeyemi around in august", [])
    sent = "\n".join(str(m.get("content")) for messages in fake_ollama.tool_rounds + fake_ollama.chat_calls for m in messages)
    assert "away most of August" in sent


def test_food_that_goes_stale_is_not_a_question_about_old_notes(session):
    from datetime import datetime

    now = datetime(2026, 12, 26)
    assert composer_advice.answer(session, "why does bread go stale and what stops it", now) is None
    assert composer_advice.answer(session, "which notes are going stale", now)
