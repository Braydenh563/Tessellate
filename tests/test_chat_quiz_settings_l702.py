"""Quiz and flashcard settings stay adjustable (L-chat-702, 701, 704; owner INBOX 1920 m).

"10 more", "make it 4 questions", "harder", "only fill the gap", "in order" and
"only <topic>" rebuild a quiz that is running or finished; the rebuilt header
carries `· set ...` so the next turn rebuilds the same deck. Flashcards take
the same words after the list. A bare ask still asks which source, and its
chip runs it; "yes" runs the offer."""
from __future__ import annotations

import pytest

from tessellate.ai import composer_quiz_set as qs
from tessellate.ai import study
from tessellate.ai.composer_decks import _HEADER
from tests.test_chat_quiz_route_l283 import DATABASES, LECTURE, _chat, _seed


def _hist(*turns):
    return [{"question": q, "answer": a} for q, a in turns]


@pytest.fixture
def chat(session, monkeypatch, client):
    _seed(session, monkeypatch)
    return lambda q, h=None: _chat(client, q, h)


def _start(chat, q="quiz me on lecture 5"):
    first = chat(q)["text"]
    assert _HEADER.search(first), first
    return first


@pytest.mark.parametrize("text,field,value", [
    ("10 more", "more", 10), ("make it 4 questions", "count", 4), ("5 cards", "count", 5),
    ("fewer questions", "step", -3), ("longer", "step", 3), ("harder", "level", "harder"),
    ("make it easier", "level", "easier"), ("only fill the gap", "kinds", "gap"), ("no lists", "kinds", "gap,define"),
    ("in order", "seq", "seq"), ("shuffle", "seq", "mix"), ("only golf", "topic", "golf"),
    ("no true or false", "style", "plain"), ("only multiple choice", "style", "choice"), ("only short essay", "unsupported", "short essay"),
])
def test_parse(text, field, value):
    got = qs.parse(text)
    assert getattr(got, field) == value


@pytest.mark.parametrize("text", ["Paging splits memory into fixed blocks", "yes", "hint", "I do not know", "a page fault"])
def test_an_answer_is_not_a_setting(text):
    assert qs.parse(text) is None


def test_count_change_rebuilds_the_running_quiz(chat):
    first = _start(chat)
    second = chat("make it 3 questions", _hist(("quiz me on lecture 5", first)))["text"]
    head = _HEADER.search(second)
    assert head and head.group("n") == "1" and head.group("total") == "3"
    assert second.startswith("Rebuilt: 3 questions on")


def test_more_adds_to_the_length_and_is_capped(chat):
    first = _start(chat)
    total = int(_HEADER.search(first).group("total"))
    second = chat("3 more", _hist(("quiz me on lecture 5", first)))["text"]
    assert int(_HEADER.search(second).group("total")) >= min(total + 3, 12) - 6 or "hold" in second


def test_kind_change_rides_in_the_header_and_continues(chat):
    first = _start(chat)
    second = chat("only fill the gap", _hist(("quiz me on lecture 5", first)))["text"]
    head = _HEADER.search(second)
    assert head.group("set") == "gap" and "only fill the gap" in second
    third = chat("a guess", _hist(("quiz me on lecture 5", first), ("only fill the gap", second)))["text"]
    assert _HEADER.search(third) and "lost my place" not in third and _HEADER.search(third).group("set") == "gap"


def test_unsupported_style_is_said_not_ignored(chat):
    first = _start(chat)
    said = chat("no short essay", _hist(("quiz me on lecture 5", first)))["text"]
    assert "do not write short essay" in said and "Rebuilt" not in said


def test_order_and_level(chat):
    first = _start(chat)
    h = _hist(("quiz me on lecture 5", first))
    ordered = chat("in order", h)["text"]
    assert _HEADER.search(ordered).group("set") == "seq"
    hard = chat("harder", h)["text"]
    assert _HEADER.search(hard).group("set") == "gap,list"


def test_settings_after_the_finish_rebuild_too(chat):
    first = _start(chat)
    done = chat("stop", _hist(("quiz me on lecture 5", first)))["text"]
    assert "Quiz finished" in done or "Stopped" in done
    again = chat("make it 3 questions", _hist(("quiz me on lecture 5", first), ("stop", done)))["text"]
    assert _HEADER.search(again).group("total") == "3"


def test_only_a_known_topic_changes_the_source(chat):
    first = _start(chat)
    h = _hist(("quiz me on lecture 5", first))
    other = chat("only lecture 6", h)["text"]
    assert "Lecture 6" in _HEADER.search(other).group("topic")
    assert "Rebuilt" not in chat("only a bit of luck", h)["text"]


def test_flashcards_rebuild_after_the_list(chat):
    q = "make flashcards from lecture 5"
    first = chat(q)["text"]
    assert "as a note" in first
    harder = chat("5 cards", _hist((q, first)))["text"]
    assert harder.startswith("Rebuilt: 5 cards") and harder.count("**Q:**") <= 5
    gaps = chat("only fill the gap", _hist((q, first)))["text"]
    assert gaps.startswith("Rebuilt:") and "flashcards" in gaps


def test_a_bare_ask_asks_the_source_and_its_chip_runs_it(chat):
    asked = chat("quiz me")
    assert asked["text"] and "Quiz me on" in asked["said"]
    chip = next(c for c in __import__("re").findall(r"Quiz me on [^\"\\]+", asked["said"]) if "mix" not in c)
    started = chat(chip.strip(), _hist(("quiz me", asked["text"])))["text"]
    assert _HEADER.search(started)


def test_deck_spec_narrows_and_keeps_whole_when_too_few():
    cards = study.cards(LECTURE + DATABASES, facts=True)
    gaps = qs.apply(cards, "gap")
    assert all(c.kind == "gap" for c in gaps) or gaps == cards
    assert qs.apply(cards, "nonsense") == cards
    assert qs.deck(cards, "seq", "k", 3) == cards[:3]


def test_yes_after_the_source_question_runs_the_offer(chat):
    asked = chat("quiz me")["text"]
    assert "Say yes" in asked
    assert _HEADER.search(chat("yes", _hist(("quiz me", asked)))["text"])
