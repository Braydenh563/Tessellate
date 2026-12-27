"""A where, who or how much question answered with the typed span of the sentence that holds it (L-chat-936).

"How much did the flights cost" was sent to web search, "who do I pay rent to" was told no note gives a
price, "where did I buy the bike" was told the notes do not say where, and "who is my lecturer" led with
the lecture room: each reader matched the question's shape and none looked at what the sentence holds. Here
the question is read once into its slot (a place, a person, an amount) and the words it is about; the
notes' sentences are read for the one that holds those words and a span of that type (the recogniser's:
a place, a person, a number or quantity), and the answer leads with the span and quotes the sentence.

None when no sentence holds both, or two notes fill the slot equally, so the turn goes on to the readers
as before. What those readers already lead with is left to them: a sum ("how much did I spend"), a person
("who is Sam"), where a thing is ("where is book club"), the diary, the app's own places, and follow-ups
that name no thing ("where is it", read by `ask_focus`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import arithmetic, ask_claim, ask_focus, recognise, standing_amounts

_ASKS = re.compile(
    r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*(?P<ask>how much|where|who)\s+(?P<aux>is|are|was|were|am|do|does|did|will|would)\s+(?P<rest>.+?)[?.!\s]*$", re.I)
#: Another reader's question: a sum, a rate, the diary, a thing named only by a pronoun, the app itself.
_OTHERS = re.compile(
    r"\b(?:it|that|this|they|them|those|these|he|she|there|you|your|spend|spent|total|altogether|save|saved|left|budget|each|per|every|"
    r"today|tomorrow|tonight|yesterday|week|month|year|notes?|settings?|app|button|find|bin|trash|many|or)\b", re.I)
_KINDS = {"how much": ("number", "quantity", "money"), "where": ("place",), "who": ("person",)}
#: The asking words: "how much did X cost" is about X, "who do I pay rent to" about the rent.
_WEAK = frozenset({"cost", "pay", "price", "get", "go", "going", "money", "worth", "charge"})
#: A debt is not a price: "Tom owes me 50 for the concert tickets" does not say what the tickets cost.
_DEBT = re.compile(r"\bow(?:e|es|ed|ing)\b", re.I)
_PRICED = re.compile(rf"(?:{ask_focus._COST_BEFORE.pattern}|(?:have|has|had|got)\s+[£$€]?$|:\s*[£$€]?$)", re.I)
_HANDED = re.compile(r"\b(?:to|with|by|from)\s+$", re.I)


@dataclass(frozen=True)
class Slot:
    """A question's slot ("how much", "where", "who"), the stems it is about, and who does it ("do I owe")."""

    ask: str
    about: tuple[str, ...]
    doing: ask_claim.Claim | None = None


def _elsewhere(ask: str, aux: str, rest: str) -> bool:
    """"Who is Sam" asks for everything on Sam, "how much did I pay" for a sum, and "where is book club"
    is led by the composer's place reader: the slot read here is the one their shapes miss."""
    mine = bool(re.match(r"(?:i|we)\b", rest, re.I))
    if ask == "who":
        return aux in ("is", "are", "was", "were") and not re.match(r"(?:my|our|the)\b", rest, re.I)
    return aux == "did" and mine if ask == "how much" else not (aux == "did" and mine)


def read(question: str, now: datetime, words: ask_claim.Words) -> Slot | None:
    """The slot a question asks for and what it is about; None for any other sentence."""
    found = _ASKS.match(" ".join((question or "").split()))
    if not found or _OTHERS.search(found["rest"]):
        return None
    aux, rest, ask = found["aux"].lower(), found["rest"], found["ask"].lower()
    if _elsewhere(ask, aux, rest):
        return None
    held = words(rest)
    about = tuple(w for w in held if w not in _WEAK) or tuple(held)
    doer = re.match(r"(?:i|we)\s+(?P<verb>\w+)\b", rest, re.I) if aux in ("do", "does", "did") else None
    verb = (words(doer["verb"]) or [""])[0] if doer else ""
    doing = ask_claim.Claim((), (), "", (), "i", verb, False) if verb else None
    return Slot(ask, about, doing) if about else None


def _done_to(words: ask_claim.Words, slot: Slot, sentence: str) -> str:
    """"Played Northbridge on 12 December", "I owe Priya 20": the name the asked verb was done to."""
    for found in re.finditer(r"\b(?P<verb>\w+)\s+(?P<name>[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+)*)", sentence):
        if (words(found["verb"]) or [""])[0] in slot.about:
            return found["name"]
    return ""


def _whole(sentence: str, best) -> str:  # noqa: ANN001
    """"£90 (2 x £45)" for the unit price `best`, "" when the line writes no count before it."""
    found = arithmetic.times(sentence, best.start, best.value[0] if isinstance(best.value, tuple) else best.value) if best else None
    return f"{re.sub(r'[0-9.,]+', '', best.text).strip()}{found[1]:,.10g} ({found[0]} x {best.text})" if found else ""


#: "How much do I pay for Disney" of "Cancelled Disney, 7.99 a month".
_NOTHING_NOW = "nothing now"


def _beside(words: ask_claim.Words, slot: Slot, sentence: str) -> str:
    """The standing amount beside the thing asked about: "32 a month" of "Netflix is 10.99 a month, gym 32", asked of the gym."""
    asked = [w for w in slot.about if w != "subscription"]
    for amount in standing_amounts.read(sentence, lambda name: any(ask_claim.same(w, set(words(name))) for w in asked)):
        if any(ask_claim.same(w, set(words(amount.clause))) for w in asked):
            figure = ask_focus._figure(amount.value, amount.sign)  # noqa: SLF001
            return _NOTHING_NOW if amount.over and slot.doing else f"{figure} a {amount.per}"
    return ""


def _amount(words: ask_claim.Words, slot: Slot, sentence: str, spans: list, typed: list) -> str:
    if _DEBT.search(sentence) and "owe" not in slot.about:
        return ""
    if beside := _beside(words, slot, sentence):
        return beside
    #: A bare number is an amount only where the sentence prices it ("cost 340", "is 60"): "terminal 2" is a name.
    typed = [s for s in typed if s.kind != "number" or _PRICED.search(sentence[: s.start])]
    best = (typed or [None])[0]
    over = next((s for s in spans if best and s.kind == "duration" and 0 <= s.start - best.end <= 1), None)
    return _whole(sentence, best) or (sentence[best.start: over.end] if over else best.text if best else "")


def _named(slot: Slot, sentence: str, fresh: list, typed: list) -> list:
    if slot.ask == "who":
        #: "paid to Ray White": who it goes to may be a firm, which the recogniser types as a place.
        return typed or [s for s in fresh if s.kind == "place" and _HANDED.search(sentence[: s.start])]
    #: Where a thing was bought or done: the seller after "from", or the name the asked verb was done to.
    return [s for s in typed if re.search(r"\bfrom\s+(?:the\s+)?$", sentence[: s.start], re.I)]


def _span(words: ask_claim.Words, slot: Slot, sentence: str, now: datetime) -> str:
    """The words of `sentence` that fill the slot: the recogniser's span of that type, never the thing asked about."""
    spans = sorted((s for s in recognise.recognise(sentence, now=now) if s.rank == 0), key=lambda s: s.start)
    fresh = [s for s in spans if not set(words(s.text)) & set(slot.about)]
    typed = [s for s in fresh if s.kind in _KINDS[slot.ask]]
    if slot.ask == "how much":
        return _amount(words, slot, sentence, spans, typed)
    named = _named(slot, sentence, fresh, typed)
    return named[0].text if named else _done_to(words, slot, sentence)


def _filled(words: ask_claim.Words, slot: Slot, now: datetime, title: tuple[str, ...], at: int, sentence: str) -> tuple | None:
    """(rank, span) when `sentence` fills the slot; the rank is how much of what was asked it says itself,
    then whether its note is titled for it, then how near the note's opening it is."""
    if slot.doing and ask_claim.other_way(words, slot.doing, sentence):
        return None
    own = {w for w in slot.about if ask_claim.same(w, set(words(sentence)))}
    named = {w for w in slot.about if w not in own and ask_claim.same(w, set(title))}
    span = _span(words, slot, sentence, now)
    #: An amount under a title alone ("Flights $1,240" in the trip's note) is one line of a sum, not the trip's cost.
    if not span or not (own or (named and slot.ask != "how much")):
        return None
    #: "Who is the kitchen contractor" is never the name in a line that says neither word of it, or only one ("Cabinets
    #: from Hartwell" under Kitchen): the line and its title say all that was asked, or it is another's name.
    if slot.ask == "who" and slot.doing is None and len(own) + len(named) < len(slot.about):
        return None
    return (len(own), len(named), -at), span


def _best(session: Session, slot: Slot, now: datetime, words: ask_claim.Words) -> tuple | None:
    """(rank, span, sentence, note id, content) of the sentence that fills the slot best; None when no sentence
    does, or two notes fill it as well as each other: that is a sum or a choice, and the composer's readers lay it out."""
    best, tied = None, 0
    for note_id, content, title, sentences in ask_claim.notes(session, words):
        noted = {w for s in sentences for w in words(s)} | set(title)
        if not all(ask_claim.same(w, noted) for w in slot.about):
            continue
        for at, sentence in enumerate(sentences):
            filled = _filled(words, slot, now, title, at, sentence)
            if filled is None:
                continue
            level = best is not None and filled[0][:2] == best[0][:2]
            tied += level and note_id != best[3]
            if best is None or filled[0] > best[0]:
                tied *= level
                best = (*filled, sentence, note_id, content)
    return None if tied else best


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:
    """(the answer, the note it quotes, what was asked about) when a visible note's sentence fills the slot."""
    slot = read(question, now, words)
    if slot is None:
        return None
    best = _best(session, slot, now, words)
    if best is None:
        return None
    _, span, sentence, note_id, content = best
    text = f"{ask_focus.opening(span)}: {ask_focus.quoted(sentence)}, {ask_focus._cited(note_id, content)}."
    return text, note_id, " ".join(slot.about)
