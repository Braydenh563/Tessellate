"""Quiz me, made obvious (L-chat-301, CHAT_PLAN decisions 75 and 82).

The owner, 2026-12-06: "the quizes are unintuitive to use". A bare "quiz me"
in Chat with no model quizzed the last note opened, a 23-word note, and said
it "has too little I can ask about: I look for definitions ("X is Y", "Term:
meaning"), bold terms, lists under headings and Q: / A: pairs"; the "sure"
that followed was read as small talk with a search for "quiz".

Now a bare ask offers the notes that have enough to ask about, with a mix of
them as the default a yes starts; a thin note names others instead; an empty
notebook of askable notes says so in one sentence with one action; the
finish says what a yes does next. Model or none (decision 75's parity)."""
from __future__ import annotations

import re

import pytest

from tessellate.ai import study
from tessellate.ai.composer_decks import QUIZ_CHIPS
from tessellate.entry import manager
from tests.test_chat_quiz_route_l283 import DATABASES, LECTURE, NOW, _chat
from tests._clock import pin_clock

THIN = ("# Subjects\n\nI'm taking one Information Technology (IT) subject and three Design subjects "
        "this semester, and the IT one is on Tuesday mornings.")
ANSWERS = {c.q: c.a for c in study.cards(LECTURE) + study.cards(DATABASES)}
JARGON = ("Q: / A:", "“X is Y”", "Term: meaning", "too little I can ask")


def _seed(session, monkeypatch, *, askable: bool = True) -> int:
    pin_clock(monkeypatch, NOW)
    if askable:
        manager.create_entry(session, LECTURE, "Uni")
        manager.create_entry(session, DATABASES, "Uni")
    thin = manager.create_entry(session, THIN, "Uni")
    session.commit()
    return thin.id


@pytest.fixture(params=["model", "none"])
def client_for(request, monkeypatch):
    """A Chat client with a model up (one that would count notes if asked) or none."""
    if request.param == "model":
        fake = request.getfixturevalue("fake_ollama")
        request.getfixturevalue("fake_embeddings")
        fake.calls(("count_notes", {}))
        return request.getfixturevalue("ai_client")
    return request.getfixturevalue("client")


def _turn(client, question: str, history: list | None = None, **extra) -> dict:
    if not extra:
        return _chat(client, question, history)
    import json

    events: dict[str, list] = {}
    body = {"question": question, "history": history or [], "use_tools": True, **extra}
    with client.stream("POST", "/chat/stream", json=body) as response:
        for line in response.iter_lines():
            if line.strip():
                event = json.loads(line)
                events.setdefault(event["type"], []).append(event)
    events["text"] = "".join(e.get("delta", "") for e in events.get("answer", []))
    events["said"] = json.dumps(events)
    return events


def _asks(events: dict) -> list[str]:
    """The chips under the reply: an "ask" offer's (`digestOffer`, ask-compose.js)."""
    return [a for e in events.get("offer", []) if e["offer"].get("kind") == "ask" for a in e["offer"].get("asks", [])]


def test_a_bare_quiz_me_never_takes_the_last_opened_thin_note(client_for, session, monkeypatch):
    thin = _seed(session, monkeypatch)
    events = _turn(client_for, "quiz me", open_note_id=thin)
    said = events["text"]
    assert "Subjects" not in said and "question 1 of" not in said, said
    assert not any(j in said for j in JARGON), said
    assert "Lecture 5: Operating systems" in said and "Lecture 6: Databases" in said, said
    assert said.rstrip().endswith("Say yes to start a mixed quiz from these notes."), said
    assert _asks(events)[0] == "Quiz me on a mix of my notes", _asks(events)


@pytest.mark.parametrize("yes", ["sure", "yes", "ok", "go on"])
def test_a_yes_after_the_offer_starts_the_mix(client_for, session, monkeypatch, yes):
    thin = _seed(session, monkeypatch)
    first = _turn(client_for, "quiz me", open_note_id=thin)["text"]
    events = _turn(client_for, yes, [{"question": "quiz me", "answer": first}], open_note_id=thin)
    said = events["text"]
    assert "**Quiz on your notes** · question 1 of 6" in said, said[:500]
    assert "look up" not in said and "“quiz”" not in said, said[:500]
    assert "Lecture 5" in said and "Lecture 6" in said, said[:500]


def test_a_named_thin_note_points_at_notes_with_enough(client_for, session, monkeypatch):
    _seed(session, monkeypatch)
    said = _turn(client_for, "quiz me on subjects")["text"]
    assert not any(j in said for j in JARGON), said
    assert "too short to quiz you on" in said and "Lecture 5: Operating systems" in said, said
    assert said.rstrip().endswith("Say yes to start a mixed quiz from these notes."), said
    cards = _turn(client_for, "make flashcards from subjects")["text"]
    assert "too short to make flashcards from" in cards and not any(j in cards for j in (*JARGON, "Term: what")), cards
    assert "Say yes for flashcards from “" in cards, cards


def test_nothing_askable_is_one_plain_sentence_and_one_action(client_for, session, monkeypatch):
    _seed(session, monkeypatch, askable=False)
    for ask in ("quiz me", "quiz me on subjects"):
        events = _turn(client_for, ask)
        said = events["text"].strip()
        assert not any(j in said for j in JARGON), said
        assert "\n" not in said and said.count(". ") == 0, said
        assert "enough" in said and "quiz you on" in said, said
        assert _asks(events) == ["How do I quiz myself?"], _asks(events)


def test_the_one_action_lands_on_the_guide_topic(client, session, monkeypatch):
    """With no model the chip is answered from the Guide's study topic, not a
    search of the notes (a model reads the same topic as its help block)."""
    _seed(session, monkeypatch, askable=False)
    helped = _turn(client, "How do I quiz myself?")["text"]
    assert "definitions, bold terms and lists" in helped, helped


def _take(client, start: str, replies: list[str], history=None, *, keep: int = 99) -> tuple[list[dict], str]:
    """A quiz run; `keep` is how many turns the page sends (MAX_CLIENT_HISTORY, capture-ask.js)."""
    history = list(history or [])
    said, question = _turn(client, start, history[-keep:])["text"], start
    for reply in replies:
        history.append({"question": question, "answer": said})
        asked = said[[m.end() for m in re.finditer(r"\*\*Quiz on [^\n]+", said)][-1]:].lstrip("\n").split("\n\n", 1)[0].strip()
        question = ANSWERS[asked] if reply == "right" else reply
        said = _turn(client, question, history[-keep:])["text"]
    history.append({"question": question, "answer": said})
    return history, said


def test_a_mixed_quiz_runs_to_a_score_and_a_yes_retries_the_misses(client_for, session, monkeypatch):
    _seed(session, monkeypatch)
    history, said = _take(client_for, "quiz me on a mix of my notes", ["right", "skip", "right", "right", "skip", "right"])
    assert "Quiz finished on **your notes**: you got 4 of 6" in said, said
    assert said.rstrip().endswith("Say yes to retry the 2 you missed."), said
    again = _turn(client_for, "sure", history)["text"]
    assert "question 1 of 2" in again and "retry" in again, again[:400]


def test_a_clean_score_offers_another_round(client_for, session, monkeypatch):
    _seed(session, monkeypatch)
    history, said = _take(client_for, "quiz me on lecture 6 with 2 questions", ["right", "right"])
    assert "you got 2 of 2" in said and said.rstrip().endswith("Say yes for another round on “Lecture 6: Databases”."), said
    again = _turn(client_for, "yes", history)["text"]
    assert "**Quiz on Lecture 6: Databases** · question 1 of" in again, again[:400]


def test_every_question_says_how_to_go_on_and_stop(client_for, session, monkeypatch):
    _seed(session, monkeypatch)
    first = _turn(client_for, "quiz me on lecture 5 with 3 questions")
    second = _turn(client_for, "skip", [{"question": "quiz me on lecture 5 with 3 questions", "answer": first["text"]}])
    for events in (first, second):
        assert _asks(events) == QUIZ_CHIPS, _asks(events)


def test_misses_survive_the_four_turns_the_page_sends(client_for, session, monkeypatch):
    """The page sends the last four turns; a stop after misses early in a long
    run still offers their retry (the header carries them)."""
    _seed(session, monkeypatch)
    history, said = _take(client_for, "quiz me on a mix of my notes", ["skip", "no idea", "right", "right", "hint", "right", "stop"], keep=4)
    assert "you got 3 of 5" in said and said.rstrip().endswith("Say yes to retry the 2 you missed."), said
    again = _turn(client_for, "yes", history[-4:])["text"]
    assert "question 1 of 2" in again, again[:400]
    hint = _turn(client_for, "hint", history[-3:] + [{"question": "yes", "answer": again}])
    assert _asks(hint) == QUIZ_CHIPS, _asks(hint)
