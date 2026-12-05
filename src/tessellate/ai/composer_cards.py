"""Flashcards in Chat, a card at a time (L-chat-287, CHAT_PLAN decision 82).

"Study flashcards from lecture 5" shows one card's question; "Flip" (or any
guess) shows its answer; "Got it" moves on and "Again" puts the card on the
again pile, which comes round once the pass is through. The run's state rides
in the dialogue (decision 77) as the quiz's does, in a header:
`**Flashcards from X** · card n of N · again 2 · pile 1, 3 · flipped`, where
the numbers are places in the deck `composer_study` makes for X, a stable
order, so a place names the same card on every turn.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_START = lazy_compile(
    r"^(?:please\s+)?(?:study|flip through|go through|drill|practi[cs]e|test me with|run through)\s+(?:the\s+|my\s+|these\s+)?(?:flash\s?-?)?cards?\s+(?:from|on|for|about)\s+(?P<t>.+?)\W*$", re.I)
_HEADER = lazy_compile(
    r"\*\*Flashcards from (?P<topic>.+?)\*\* · card (?P<n>\d+) of (?P<total>\d+)"
    r"(?: · again (?P<again>\d+(?:, \d+)*))?(?: · pile (?P<pile>\d+(?:, \d+)*))?(?P<flipped> · flipped)?")
_GOT = lazy_compile(r"^(?:got it|got|yes|yep|yeah|knew it|i knew it|easy|correct|right|next|ok|okay|good)\W*$", re.I)
_AGAIN = lazy_compile(r"^(?:again|no|nope|missed it|hard|not yet|didn'?t know|i didn'?t know|wrong|later|one more time)\W*$", re.I)
_STOP = lazy_compile(r"^(?:stop|stop the cards|quit|end|exit|enough|done|cancel|that'?s enough|i'?m done|no more)\W*$", re.I)
DONE = "Deck done"
FRONT_CHIPS = ["Flip", "Stop the cards"]
BACK_CHIPS = ["Got it", "Again"]


def _places(text: str | None) -> list[int]:
    return [int(x) for x in text.split(", ")] if text else []


def _header(topic: str, n: int, total: int, again: list[int], pile: list[int], *, flipped: bool = False) -> str:
    return (f"**Flashcards from {topic}** · card {n} of {total}" + (f" · again {', '.join(map(str, again))}" if again else "")
            + (f" · pile {', '.join(map(str, pile))}" if pile else "") + (" · flipped" if flipped else ""))


def _last(history: list[dict]) -> str:
    return str((history or [{}])[-1].get("answer") or "") if history else ""


def _running(answer: str) -> re.Match | None:
    """The last cards header of a run still going, or None."""
    found = None
    for found in _HEADER.finditer(answer or ""):
        pass
    return found if found is not None and DONE not in answer else None


def owns(question: str, history: list[dict]) -> bool:
    """A request to study a deck, or a reply to a card still showing."""
    return bool(_START.match(" ".join((question or "").split()))) or _running(_last(history)) is not None


def _deck(ctx, topic: str) -> list[tuple[str, str]]:  # noqa: ANN001  (composer_study.Ctx; that module imports this one)
    from tessellate.ai import composer_study

    made = composer_study.flashcards(ctx, topic)
    return list((made.study or {}).get("cards") or []) if made is not None else []


def answer(ctx):  # noqa: ANN001, ANN201  (composer_study.Ctx and Reply)
    """The cards run's reply this turn, or None when the turn is not one."""
    question = " ".join((ctx.asked or ctx.question or "").split())  # the words said, not a follow-on's rewrite
    start = _START.match(question)
    if start:
        return _begin(ctx, start.group("t"))
    head = _running(ctx.last_answer)
    return _turn(ctx, head, question) if head is not None else None


def _begin(ctx, topic: str):  # noqa: ANN001, ANN202
    """The deck's first card; a source with no cards gets the deck reader's
    own answer (which note, or why there are none)."""
    from tessellate.ai import composer_study

    made = composer_study.flashcards(ctx, topic)
    deck = list((made.study or {}).get("cards") or []) if made is not None else []
    if not deck:
        return made
    return composer_study.Reply(f"{_header(topic, 1, len(deck), [], [])}\n\n{deck[0][0]}", asks=FRONT_CHIPS)


def _turn(ctx, head: re.Match, question: str):  # noqa: ANN001, ANN202
    from tessellate.ai.composer_study import Reply

    topic, n = head.group("topic"), int(head.group("n"))
    again, pile = _places(head.group("again")), _places(head.group("pile"))
    deck = _deck(ctx, topic)
    order = pile or list(range(1, len(deck) + 1))
    if not deck or n > len(order) or order[n - 1] > len(deck):
        return None
    q, a = deck[order[n - 1] - 1]
    if _STOP.match(question):
        return _finish(topic, len(deck), stopped=(n, len(order)))
    if not head.group("flipped"):
        return Reply(f"{_header(topic, n, len(order), again, pile, flipped=True)}\n\n{q}\n\n**A:** {a}", asks=BACK_CHIPS)
    if not (_GOT.match(question) or _AGAIN.match(question)):
        return Reply(f"Say “got it” or “again”.\n\n{head.group(0)}\n\n{q}\n\n**A:** {a}", asks=BACK_CHIPS)
    if _AGAIN.match(question):
        again = [*again, order[n - 1]]
    return _next(topic, deck, order, n, again, pile)


def _next(topic: str, deck: list[tuple[str, str]], order: list[int], n: int, again: list[int], pile: list[int]):  # noqa: ANN202
    from tessellate.ai.composer_study import Reply

    if n < len(order):
        return Reply(f"{_header(topic, n + 1, len(order), again, pile)}\n\n{deck[order[n] - 1][0]}", asks=FRONT_CHIPS)
    if not again:
        return _finish(topic, len(deck))
    lead = f"The again pile: {len(again)} card{'' if len(again) == 1 else 's'} once more."
    return Reply(f"{lead}\n\n{_header(topic, 1, len(again), [], again)}\n\n{deck[again[0] - 1][0]}", asks=FRONT_CHIPS)


def _finish(topic: str, size: int, *, stopped: tuple[int, int] | None = None):  # noqa: ANN202
    from tessellate.ai.composer_study import Reply

    if stopped:
        text = f"{DONE} for now: stopped at card {stopped[0]} of {stopped[1]} from **{topic}**."
    else:
        text = f"{DONE}: every one of the {size} cards from **{topic}** marked got it."
    return Reply(text, asks=[f"Study flashcards from {topic}", f"Quiz me on {topic}"])
