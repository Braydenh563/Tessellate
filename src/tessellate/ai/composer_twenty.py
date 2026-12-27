"""20 questions with no model running: they think of a thing, Chat asks (L-chat-8402).

Nothing is kept between turns: each question says what was answered so far. A "yes" typed in a game is put as the whole ask it stands for ("20 questions: yes, no"), as
every follow-on to a general answer is (`composer_follow_general`), and the game is played again from its first answer: the
same answers always lead to the same question. One wrong answer does not lose it: the things that fit best are kept."""

from __future__ import annotations

import functools
import re
from pathlib import Path

_FILE = Path(__file__).parent / "data" / "general_twenty.txt"
ROUNDS = 20
NAME = "20 questions"
#: The buttons under a question.
REPLIES = ["Yes", "No", "Not sure"]

#: "Ask me 20 questions on photosynthesis" is a quiz.
_ASKED = re.compile(r"^(?!.*\b(?:ask|quiz|test|give|write|make|generate|answered|got)\b).*\b(?:20|twenty) questions\b(?!:| (?:about|on|from|for|to|in|per|out)\b)", re.I)
_ANSWERS = {
    "yes": re.compile(r"\W*(?:yes|yep|yeah|yup|ya|y|correct|right|true|it (?:is|does|can|has|would)|of course|definitely|usually|mostly)\b(?: (?:it|you|they|please|definitely|usually|mostly)\b.{0,20})?\W*$", re.I),
    "no": re.compile(r"\W*(?:no|nope|nah|n|wrong|false|never|not (?:really|usually|at all)|it (?:isn'?t|doesn'?t|can'?t|hasn'?t|wouldn'?t))\b(?: (?:it|you|they|not)\b.{0,20})?\W*$", re.I),
    "unsure": re.compile(r"\W*(?:(?:i )?(?:don'?t know|dunno|have no idea)|idk|not sure|unsure|maybe|sometimes|it depends|depends|kind of|sort of|both|either|a bit|possibly|perhaps|skip)\W*$", re.I),
}
_PLAYED = re.compile(rf"{NAME}: (?P<said>(?:yes|no|unsure)(?:, (?:yes|no|unsure))*)$")
#: A question of the game still open, with what was answered before it.
_ON = re.compile(r"^Question (?P<number>\d+): [^\n]+\?(?:\n\n_So far: (?P<said>[a-z, ]+)\._)?\s*$", re.M)
_THOUGHT = re.compile(r"\b(?:i(?:'?ve| have)?|already) (?:already )?(?:thought of|got|thinking of|have) (?:something|one|it)\b", re.I)
#: "Is it an animal?", as everybody opens.
_FIRST = "a"


@functools.lru_cache(maxsize=1)
def _table() -> tuple[dict[str, str], dict[str, frozenset[str]]]:
    asks: dict[str, str] = {}
    things: dict[str, frozenset[str]] = {}
    for line in _FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        if " = " in line:
            name, true_of = line.split(" = ")
            things[name] = frozenset(true_of.split())
        else:
            letter, ask = line.split(": ", 1)
            asks[letter] = ask
    return asks, things


def _fitting(said: dict[str, bool], out: set[str]) -> list[str]:
    """The things not yet guessed that the answers fit best: all of them, or all but the fewest."""
    _asks, things = _table()
    misses = {name: sum((letter in true_of) != answer for letter, answer in said.items()) for name, true_of in things.items() if name not in out}
    least = min(misses.values(), default=0)
    return [name for name, missed in misses.items() if missed == least]


def _next(said: dict[str, bool], asked: set[str], out: set[str], left: int) -> tuple[str, str]:
    """What is asked next: ("ask", letter), the one that parts what is left most evenly, or ("guess", thing)."""
    asks, things = _table()
    if not asked:
        return "ask", _FIRST
    fit = _fitting(said, out)
    if len(fit) > 1 and left > 1:
        even = {letter: abs(2 * sum(letter in things[name] for name in fit) - len(fit)) for letter in asks if letter not in asked}
        best = min(even, key=lambda letter: even[letter], default="")
        if best and even[best] < len(fit):
            return "ask", best
    return ("guess", fit[0]) if fit else ("", "")


def _told(kind: str, what: str, number: int) -> str:
    asks, _things = _table()
    return f"Question {number}: {asks[what]}" if kind == "ask" else f"Question {number}: Is it **{what}**?"


def _turn(answers: list[str]) -> str:
    said: dict[str, bool] = {}
    asked: set[str] = set()
    out: set[str] = set()
    for number, answer in enumerate([*answers, ""], 1):
        kind, what = _next(said, asked, out, ROUNDS + 1 - number)
        if not kind or number > ROUNDS:
            return "" if answer else "You win, I have run out of questions. What was it?"
        if not answer:
            return _told(kind, what, number)
        if kind == "ask":
            asked.add(what)
            if answer != "unsure":
                said[what] = answer == "yes"
        elif answer == "yes":
            return f"Got it, {what}, in {number} question{'s' if number > 1 else ''}. Say “20 questions” for another go." if number == len(answers) else ""
        else:
            out.add(what)
    return ""


def _tally(answers: list[str]) -> str:
    return f"\n\n_So far: {', '.join(answers)}._"


def played(question: str) -> str:
    """What is said in a game: its first question, the next one, or how it ended; "" for anything else."""
    if found := _PLAYED.match(question):
        answers = found["said"].split(", ")
        said = _turn(answers)
        return said + _tally(answers) if open_in(said) else said
    if not _ASKED.search(question) or len(question.split()) > 14:
        return ""
    lead = "Good, keep it in your head." if _THOUGHT.search(question) else "Think of an animal, a food, or something in the house or out of doors, and keep it in your head."
    return f"{lead} Answer yes, no or not sure.\n\n{_turn([])}"


def open_in(said: str) -> bool:
    return _ON.search(said) is not None


def carried(question: str, last_answer: str) -> str:
    """The game a "yes" goes on with, as one whole ask, from the question it answers; "" when none is on."""
    answer = next((name for name, pattern in _ANSWERS.items() if pattern.match(question)), "")
    on = _ON.search(last_answer or "")
    if not answer or not on:
        return ""
    before = on["said"].split(", ") if on["said"] else []
    return f"{NAME}: {', '.join([*before, answer])}" if len(before) + 1 == int(on["number"]) else ""
