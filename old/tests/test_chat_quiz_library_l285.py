"""Quizzes and flashcard decks in the Library (L-chat-285, CHAT_PLAN decision 82).

A quiz started in Chat, and a deck made there, are kept in the Library as
their own kinds ("quiz", "deck"): one item per source however often it is
retaken, carrying the words that retake it in Chat and, for a quiz, the last
score. Deleting one is a document's delete."""
from __future__ import annotations

import re

from tests.test_chat_quiz_route_l283 import _chat, _seed


def _library(client, kind: str) -> list[dict]:
    return [i for i in client.get("/library").json()["items"] if i["kind"] == kind]


def _chat_asks(client) -> list:
    """The chips the finish of a whole quiz offers."""
    history: list[dict] = []
    question = "quiz me on lecture 5 with 3 questions"
    said = _chat(client, question)
    while "Quiz finished" not in said["text"]:
        history.append({"question": question, "answer": said["text"]})
        question = "skip"
        said = _chat(client, question, history)
    return [e.get("label") or e for e in said.get("offer", [])] + [said["said"]]


def _quiz(client, words: str, count: int = 3, *, save: bool = False) -> list[str]:
    """A whole quiz in Chat, every question skipped; the answers said. `save`: then "Save this quiz" (L-chat-691)."""
    history: list[dict] = []
    question = f"{words} with {count} questions"
    said = _chat(client, question)["text"]
    out = [said]
    while "Quiz finished" not in said and len(out) < count + 2:
        history.append({"question": question, "answer": said})
        question = "skip"
        said = _chat(client, question, history)["text"]
        out.append(said)
    if save:
        history.append({"question": question, "answer": said})
        out.append(_chat(client, "Save this quiz", history)["text"])
    return out


def test_a_quiz_is_kept_in_the_library_when_the_person_saves_it_not_at_the_start(client, session, monkeypatch):
    _seed(session, monkeypatch)
    started = _chat(client, "quiz me on lecture 5")
    assert not _library(client, "quiz") and "Saved to your Library" not in started["text"]
    said = _quiz(client, "quiz me on lecture 5", save=True)
    assert "Save this quiz" in " ".join(str(e) for e in _chat_asks(client)), "the finish offers the save"
    assert "Saved to your Library as “Quiz: Lecture 5: Operating systems”" in said[-1], said[-1]
    quizzes = _library(client, "quiz")
    assert len(quizzes) == 1, quizzes
    assert quizzes[0]["title"] == "Quiz: Lecture 5: Operating systems"
    assert quizzes[0]["retake"] == "Quiz me on Lecture 5: Operating systems"
    assert quizzes[0]["preview"] and "A:" not in quizzes[0]["preview"], quizzes[0]["preview"]


def test_retaking_a_quiz_keeps_one_item_with_the_last_score(client, session, monkeypatch):
    _seed(session, monkeypatch)
    _quiz(client, "quiz me on lecture 5", save=True)
    said = _quiz(client, "quiz me on lecture 5")[-1]
    got = re.search(r"you got (\d+) of (\d+)", said)
    assert got, said
    quizzes = _library(client, "quiz")
    assert len(quizzes) == 1, quizzes
    assert quizzes[0]["detail"].startswith(f"Last score {got.group(1)} of {got.group(2)}"), quizzes[0]


def test_a_group_quiz_is_its_own_item(client, session, monkeypatch):
    _seed(session, monkeypatch)
    _quiz(client, "quiz me on lecture 5", save=True)
    _quiz(client, "quiz me on my Uni notes", save=True)
    titles = sorted(i["title"] for i in _library(client, "quiz"))
    assert titles == ["Quiz: Lecture 5: Operating systems", "Quiz: Uni notes"], titles


def test_flashcards_made_in_chat_are_a_deck(client, session, monkeypatch):
    _seed(session, monkeypatch)
    #: Kept on "save them" since L-chat-758 (a deck made in Chat had saved itself).
    made = _chat(client, "make flashcards from lecture 5")
    assert not _library(client, "deck"), "a deck is kept only when asked"
    _chat(client, "save them", [{"question": "make flashcards from lecture 5", "answer": made["text"]}])
    decks = _library(client, "deck")
    assert len(decks) == 1, decks
    assert decks[0]["title"] == "Flashcards: Lecture 5: Operating systems"
    assert re.match(r"\d+ cards", decks[0]["detail"]), decks[0]
    assert decks[0]["retake"] == "Study flashcards from lecture 5"  # a card at a time in Chat (L-chat-287)
    assert not _library(client, "document"), "a deck is not also a document"


def test_a_bare_ask_keeps_nothing(client, session, monkeypatch):
    _seed(session, monkeypatch)
    _chat(client, "quiz me")
    _chat(client, "make flashcards")
    assert not _library(client, "quiz") and not _library(client, "deck")


def test_deleting_a_quiz_removes_it(client, session, monkeypatch):
    _seed(session, monkeypatch)
    _quiz(client, "quiz me on lecture 5", save=True)
    item = _library(client, "quiz")[0]
    gone = client.delete(f"/documents/{item['id']}")
    assert gone.status_code in (200, 204)
    assert not _library(client, "quiz")


def test_the_guide_and_the_library_name_the_two_kinds():
    """Reads source text because the Library's chip row is a JS table and the
    Guide topic a Python string; standing order 13 moves help with the UI."""
    from tessellate.ai import help_chat
    from tests._app_js import frontend_text

    kinds = frontend_text("library-doc-types.js")
    # Each kind also says its singular now, for the dock's count (2026-12-22).
    assert '{ key: "quiz", icon: "ph:exam", label: "Quizzes", one: "quiz" }' in kinds
    assert '{ key: "deck", icon: "ph:cards", label: "Flashcards", one: "flashcard deck"' in kinds
    body = next(t["body"] for t in help_chat.HELP_TOPICS if t["id"] == "studyhelp")
    assert "Both open in Chat again" in body  # the Guide now names quizzes and decks together


def test_a_saved_quiz_is_not_listed_as_a_document_691(client, session, monkeypatch):
    _seed(session, monkeypatch)
    _quiz(client, "quiz me on lecture 5", save=True)
    listed = _chat(client, "list all my documents")["text"]
    assert "Quiz:" not in listed, listed
