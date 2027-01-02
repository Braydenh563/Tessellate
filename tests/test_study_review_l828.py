"""L-chat-828: saved quizzes and decks form a spaced review queue. A set is due the day after it is made; a
quiz at four in five or better, or a deck run to the end, moves up a box (1, 3, 7, 14, 30, 60 days); a weaker
quiz goes back to box 1. "What's due for review" lists the due sets with their start lines as chips. Fixed clock."""

from __future__ import annotations

import datetime as dt

import pytest

from tessellate.api import study_review
from tessellate.entry import study_sets
from tessellate.core.database import Entry
from tests import _ask_set
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat

TODAY = NOW.date()


def _save(session, kind, name, **more):
    record = {"kind": kind, "name": name, "retake": f"Quiz me on {name}" if kind == "quiz" else f"Study flashcards from {name}", "cards": [("q", "a")]}
    study_sets.keep(session, [{"type": "study", "study": {**record, **more}}])


def _record(session, title):
    from tessellate.repo import study as repo

    return next(study_sets.marked(d) for d in repo.marked_rows(session) if d.title == title)


@pytest.mark.parametrize(("box", "passed", "after", "days"), [(0, True, 1, 1), (1, True, 2, 3), (5, True, 6, 60), (6, True, 6, 60), (4, False, 1, 1)])
def test_the_schedule_moves_a_box_up_or_back(box, passed, after, days):
    got = study_review.scheduled({"box": box} if box else None, passed, TODAY)
    assert got["box"] == after and got["due"] == (TODAY + dt.timedelta(days=days)).isoformat()


def test_a_quiz_passes_at_four_in_five():
    assert study_review.passed({"score": 4, "answered": 5}) and not study_review.passed({"score": 3, "answered": 5})
    assert study_review.passed({"reviewed": True}) and not study_review.passed({})


@pytest.mark.parametrize("ask", ["what's due for review", "what should I review today", "my review queue", "anything to revise?", "which decks are due"])
def test_the_queue_is_asked_in_plain_words(ask):
    assert study_review.asked(ask)


@pytest.mark.parametrize("ask", ["review my flashcards", "what is due today", "quiz me on kyoto"])
def test_other_study_turns_are_not_the_queue(ask):
    assert not study_review.asked(ask)


def test_a_new_set_is_due_the_next_day_and_a_scored_run_moves_it_on(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _save(session, "quiz", "Kyoto ideas")
    assert "Nothing is due for review today. The next is due on 22 October: Kyoto ideas." in _chat(client, "what's due for review")["text"]
    pin_clock(monkeypatch, NOW + dt.timedelta(days=1))
    reply = _chat(client, "what's due for review")
    assert reply["text"].startswith("1 saved set due for review:") and "**Kyoto ideas** (quiz), due today" in reply["text"], reply["text"]
    assert "Quiz me on Kyoto ideas" in [a for e in reply.get("offer", []) for a in e["offer"].get("asks", [])]
    study_sets.keep(session, [{"type": "study", "study": {"kind": "quiz", "name": "Kyoto ideas", "score": 5, "answered": 5}}])
    review = _record(session, "Quiz: Kyoto ideas")["review"]
    assert review == {"box": 1, "due": "2026-10-23", "last": "2026-10-22"}
    assert study_sets.detail(_record(session, "Quiz: Kyoto ideas")) == "Last score 5 of 5, review on 23 Oct"


def test_a_deck_run_to_the_end_counts_as_a_review(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _save(session, "deck", "Harbor plan")
    study_sets.keep(session, [{"type": "study", "study": {"kind": "deck", "name": "Harbor plan", "reviewed": True}}])
    assert _record(session, "Flashcards: Harbor plan")["review"]["box"] == 1


def test_an_overdue_set_says_how_late(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _save(session, "deck", "Harbor plan")
    rows = study_review.due(session, TODAY + dt.timedelta(days=4))
    assert [(r[2], study_review.said_when(r[0], TODAY + dt.timedelta(days=4))) for r in rows] == [("Harbor plan", "3 days ago")]


def test_a_set_made_from_a_note_since_made_private_is_left_out(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    note = Entry(content="Harbor plan: the dock opens in May.")
    session.add(note)
    session.commit()
    _save(session, "deck", "Harbor plan", notes=[note.id])
    later = TODAY + dt.timedelta(days=1)
    assert [r[2] for r in study_review.due(session, later)] == ["Harbor plan"]
    note.is_private = True
    session.commit()
    assert study_review.due(session, later) == []
    assert "Harbor" not in study_review.events(session, later)[0]["delta"]


def test_a_deck_saved_in_chat_is_moved_on_by_running_it_to_the_end(client, session, monkeypatch):
    """End to end through the chat route: the finished run's topic is the saved deck's name."""
    pin_clock(monkeypatch, NOW)
    client.post("/entries", json={"content": "Kyoto ideas\nThe Fushimi shrine is a row of red gates on a hill. A ryokan is a traditional inn with mats. "
                                  "Gion is the district known for tea houses. The bamboo grove is in Arashiyama. Kinkaku-ji is the golden pavilion."})
    history: list[dict] = []

    def say(question):
        reply = _chat(client, question, history)
        history.append({"question": question, "answer": reply["text"]})
        return reply["text"]

    say("make flashcards from the Kyoto ideas note")
    say("save them")
    pin_clock(monkeypatch, NOW + dt.timedelta(days=1))
    due = study_review.events(session, TODAY + dt.timedelta(days=1))
    say(due[1]["offer"]["asks"][0])
    for _ in range(30):
        if "Deck done" in say("got it"):
            break
    session.expire_all()
    assert study_review.due(session, TODAY + dt.timedelta(days=1)) == [], history[-1]["answer"]


def test_an_old_set_with_no_source_ids_is_withheld_once_its_note_is_private(client, session, monkeypatch):
    """Sets saved before the ids were kept: the source is found by the cards' words in the open notes."""
    pin_clock(monkeypatch, NOW)
    note = client.post("/entries", json={"content": "The Fushimi shrine is a row of red gates on a hill."}).json()
    _save(session, "deck", "Kyoto", cards=[("Which shrine is a row of red gates on a hill?", "Fushimi shrine")])
    later = TODAY + dt.timedelta(days=1)
    card = lambda: next(i for i in client.get("/library").json()["items"] if i["title"] == "Flashcards: Kyoto")  # noqa: E731
    assert [r[2] for r in study_review.due(session, later)] == ["Kyoto"] and "red gates" in card()["preview"]
    session.add(Entry(content="Another private note.", is_private=True))
    session.commit()
    assert [r[2] for r in study_review.due(session, later)] == ["Kyoto"], "an open note still holds the cards"
    session.get(Entry, note["id"]).is_private = True
    session.commit()
    assert study_review.due(session, later) == []
    assert "red gates" not in card()["preview"] and "private" in card()["detail"]
    found = client.get("/search", params={"q": "shrine red gates"}).json()
    assert "Kyoto" not in str(found), [h for h in found["hits"] if "Kyoto" in str(h)]


def test_an_old_set_needs_its_question_in_the_open_note_too(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    client.post("/entries", json={"content": "We flew to Paris in spring."})
    _save(session, "deck", "Clinic", cards=[("Where is my secret Harbourside clinic?", "Paris")])
    session.add(Entry(content="The Harbourside clinic is in Paris.", is_private=True))
    session.commit()
    assert study_review.due(session, TODAY + dt.timedelta(days=1)) == []
    assert "Harbourside" not in str(client.get("/documents").json())
    assert "Clinic" not in str(client.get("/library", params={"q": "Harbourside"}).json()["items"])
    assert "Harbourside" not in _ask_set._ask(client, "open my Clinic flashcards", [])["text"]


def test_a_set_made_from_no_note_is_not_held_back(session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    session.add(Entry(content="Something else.", is_private=True))
    session.commit()
    _save(session, "deck", "Cells", cards=[("What makes ATP?", "Mitochondria")], notes=[])
    assert [r[2] for r in study_review.due(session, TODAY + dt.timedelta(days=1))] == ["Cells"]
