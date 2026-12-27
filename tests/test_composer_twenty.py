"""20 questions in Chat with no model running (L-chat-8402): the row's "20 questions keeps no game"."""

from __future__ import annotations

import json

import pytest

from tessellate.ai import composer_study, composer_twenty


def _played_out(name: str, slip: int = -1) -> tuple[str, int]:
    """The end of a game about `name` answered truly, but for the answer numbered `slip`; and how many answers it took."""
    asks, things = composer_twenty._table()
    letter = {ask: key for key, ask in asks.items()}
    answers: list[str] = []
    while len(answers) <= composer_twenty.ROUNDS:
        said = composer_twenty._turn(answers)
        if not said.startswith("Question"):
            return said, len(answers)
        ask = said.split(": ", 1)[1]
        true = letter[ask] in things[name] if ask in letter else ask == f"Is it **{name}**?"
        answers.append("yes" if true != (len(answers) == slip and ask in letter) else "no")
    return "", len(answers)


@pytest.mark.parametrize("name", sorted(composer_twenty._table()[1]))
def test_every_thing_it_knows_is_guessed_in_time(name):
    said, took = _played_out(name)
    assert said.startswith(f"Got it, {name}, in {took} questions.") and took <= 12


def test_one_wrong_answer_rarely_loses_the_game():
    names = sorted(composer_twenty._table()[1])
    won = sum(_played_out(name, slip=1)[0].startswith("Got it") for name in names)
    assert won / len(names) > 0.7


@pytest.mark.parametrize(
    ("asked", "game"),
    [("20 questions", True), ("lets play 20 questions", True), ("lets play 20 questions, ive thought of something", True), ("ask me 20 questions about biology", False),
     ("20 questions on cells", False), ("I answered 20 questions in the exam", False)],
)
def test_the_game_is_told_from_a_quiz(asked, game):
    assert bool(composer_twenty.played(asked)) is game
    assert not (game and composer_study.owns(asked, []))


def _ask(client, question: str, history: list[dict]) -> tuple[str, list[str]]:
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history}) as reply:
        events = [json.loads(line) for line in reply.iter_lines() if line.strip()]
    offered = [ask for e in events if e["type"] == "offer" for ask in e["offer"].get("asks", [])]
    return "".join(e.get("delta", "") for e in events if e["type"] == "answer"), offered


def test_a_game_goes_on_over_turns_though_the_page_sends_only_the_last_few(client):
    client.post("/entries", json={"content": "# Yes list\n\nYes to the party, no to the trip."})
    history: list[dict] = []
    said, buttons = _ask(client, "let's play 20 questions", history)
    assert "Question 1: " in said and buttons == ["Yes", "No", "Not sure"]
    for number, answer in enumerate(["no", "yes it is", "not sure", "no", "Yes"], 2):
        history = [*history, {"question": "x", "answer": said}][-2:]
        said, _buttons = _ask(client, answer, history)
        assert f"Question {number}: " in said, said
    assert "_So far: no, yes, unsure, no, yes._" in said


def test_a_yes_after_anything_else_is_no_game(client):
    assert composer_twenty.carried("yes", "Shall I look in your notes?") == ""
    said, _buttons = _ask(client, "yes", [{"question": "x", "answer": "Got it, a dog, in 9 questions. Say “20 questions” for another go."}])
    assert "Question " not in said
