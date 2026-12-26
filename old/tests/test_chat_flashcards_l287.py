"""Flashcards in Chat, a card at a time (L-chat-287, CHAT_PLAN decision 82).

A deck made in Chat offers "Study flashcards from X": a card shows its
question, "Flip" shows the answer, then "Got it" moves on and "Again" puts
the card on the again pile, which comes round once the deck is through. The
run's state rides in the header (`**Flashcards from X** · card n of N ·
again 2 · pile 1, 3 · flipped`), as the quiz's does. Model or none."""
from __future__ import annotations

import re

from tessellate.ai import study
from tests import test_chat_quiz_route_l283 as route
from tests.test_chat_quiz_route_l283 import DATABASES, LECTURE

chat = route.chat  #: the fixture, model or none

ANSWERS = {c.q: c.a for c in study.cards(LECTURE) + study.cards(DATABASES)}
START = "Study flashcards from lecture 5"


def _front(text: str) -> str:
    """The question under the answer's last cards header."""
    rest = text[[m.end() for m in re.finditer(r"\*\*Flashcards from [^\n]+", text)][-1]:].lstrip("\n")
    return rest.split("\n\n", 1)[0].strip()


def _step(chat, history, question):
    said = chat(question, history)
    history.append({"question": question, "answer": said["text"]})
    return said


def test_a_deck_offers_to_study_it_card_by_card(chat):
    said = chat("make flashcards from lecture 5")["said"]
    assert START in said, said[-600:]


def test_studying_shows_one_question_and_no_answer(chat):
    events = chat(START)
    text = events["text"]
    assert "Counted your notes" not in events["said"]
    assert re.search(r"\*\*Flashcards from lecture 5\*\* · card 1 of \d+", text), text
    assert "**A:**" not in text and _front(text) in ANSWERS, text
    assert "Flip" in events["said"]


def test_flip_shows_the_answer_then_got_it_moves_on(chat):
    history: list[dict] = []
    first = _front(_step(chat, history, START)["text"])
    flipped = _step(chat, history, "Flip")
    assert ANSWERS[first] in flipped["text"] and "card 1 of" in flipped["text"], flipped["text"]
    assert "Got it" in flipped["said"] and "Again" in flipped["said"]
    nxt = _step(chat, history, "Got it")["text"]
    assert "card 2 of" in nxt and _front(nxt) != first, nxt


def test_the_again_pile_comes_round(chat):
    history: list[dict] = []
    text = _step(chat, history, START)["text"]
    total = int(re.search(r"card 1 of (\d+)", text).group(1))
    first = _front(text)
    _step(chat, history, "Flip")
    text = _step(chat, history, "Again")["text"]
    for _ in range(total - 1):
        _step(chat, history, "Flip")
        text = _step(chat, history, "Got it")["text"]
    assert "card 1 of 1" in text and _front(text) == first, text
    _step(chat, history, "Flip")
    done = _step(chat, history, "Got it")["text"]
    assert "Deck done" in done and "**Flashcards from" not in done, done


def test_stop_ends_the_run(chat):
    history: list[dict] = []
    _step(chat, history, START)
    done = _step(chat, history, "stop")["text"]
    assert "Deck done" in done and "card 2 of" not in done, done


def test_a_guess_flips_the_card_too(chat):
    history: list[dict] = []
    _step(chat, history, START)
    flipped = _step(chat, history, "no idea")["text"]
    assert "**A:**" in flipped and "flipped" in flipped, flipped


def test_the_guide_names_the_cards_run():
    """Reads source text because the Guide topic is a Python string; standing
    order 13 moves help with the feature."""
    from tessellate.ai import help_chat

    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "studyhelp")
    assert "study flashcards from" in body and "got it or again" in body
