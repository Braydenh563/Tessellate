"""Which general answers must be on exactly what was asked (L-chat-8402).

A card that shares words with a question can be about something else: "can cats eat grapes" is not after a cat that will not
eat. On health, safety, medicine, the law and who holds an office now, a wrong answer does harm, so only the card written for
that very question answers, and everything else is owned up to with the way to look it up. On any other subject a card that is
only near answers when it has every word the question turns on, and nothing it does not ask about.
"""

from __future__ import annotations

import functools
import re

from tessellate.ai import composer_known, composer_scope, composer_words_alike as likeness
from tessellate.ai.personal import must_be_exact

#: Words that say how it is asked and not of what: "are grapes bad for cats" is "can cats eat grapes".
_THE_ASKING = frozenset("safe safely unsafe ok okay fine bad good healthy unhealthy toxic poisonous dangerous harmful harm eat eating eats have having give giving feed feeding take taking drink drinking consume allowed legal illegal legally law lawful against happen happens really ever still actually alright right possible much many often long too maximum max dose dosage amount limit recommended per day daily uk".split())
#: Small words that turn an answer round.
_TURNING = frozenset("not without while before after during under over with no never more less off out".split())
_ONE_THING = {"babies": "baby", "infant": "baby", "infants": "baby", "newborn": "baby", "newborns": "baby", "puppies": "puppy", "acetaminophen": "paracetamol", "tylenol": "paracetamol", "panadol": "paracetamol", "calpol": "paracetamol",
              "advil": "ibuprofen", "nurofen": "ibuprofen", "moldy": "mould", "mouldy": "mould", "mold": "mould", "pregnancy": "pregnant", "expired": "expire", "stare": "gaze", "staring": "gaze", "kids": "child", "kid": "child", "children": "child"}
#: "While pregnant", "when I'm pregnant" and "in pregnancy" are one time.
_IN_THAT_TIME = re.compile(r"\b(?:while|during|when|in)(?: (?:im|i am|you are|youre|being|my))*(?= (?:pregnan|breast ?feed))")
_YES_OR_NO = re.compile(r"(?:is|are|can|could|should|do|does|will|would|may)\b", re.I)
_WHAT_HAPPENS = re.compile(r"^what (?:would |will )?happens?\b", re.I)
_KINDS = ((_WHAT_HAPPENS, "what happens"), (re.compile(r"\bhow (?:much|many)\b|\b(?:dose|dosage|maximum|max|limit)\b", re.I), "how much"), (re.compile(r"\bhow (?:long|soon|often|old)\b|\bwhen (?:can|should)\b|\bwhat age\b", re.I), "how long"),
          (re.compile(r"\bhow (?:to|do|does|did|can|should|is|are)\b", re.I), "how to"), (re.compile(r"\bwhy\b", re.I), "why"), (re.compile(r"^(?:who|what|which|where)\b", re.I), "what"))
#: What is worked out, said back or refused is no card's word on it.
_NO_CARD = frozenset({"maths", "draft", "urgent", "cannot", "feeling", "social", "game", "reword", "vague"})


#: "World war one", "the First World War" and "WW1" are one war.
_WAR_NAMED = re.compile(r"\b(?:world war (one|two|1|2|ii|i)|(first|second) world war|ww(1|2))\b")
_WAR_NUMBER = {"one": 1, "1": 1, "i": 1, "first": 1, "two": 2, "2": 2, "ii": 2, "second": 2}


def turns_on(text: str) -> list[str]:
    """The words a question of this sort turns on, as typed."""
    text = _WAR_NAMED.sub(lambda m: f"world war {_WAR_NUMBER[m[1] or m[2] or m[3]]}", text.lower())
    words = re.findall(r"[a-z]+|\d+", _IN_THAT_TIME.sub("", text.lower().replace("’", "").replace("'", "")))
    return [w for w in words if w in _TURNING or not (likeness.is_small(w) or w in _THE_ASKING)]


def _turns_on(text: str) -> frozenset[str]:
    """Those words, each in one form."""
    kept = (_ONE_THING.get(w, w) for w in turns_on(text))
    return frozenset(composer_known._stem(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w) for w in kept)  # noqa: SLF001


def _kind(text: str) -> str:
    return next((name for said, name in _KINDS if said.search(text)), "yes or no" if _YES_OR_NO.match(text) else "named")


#: What a card filed under a thing's name ("flying with a cold") has to say before it answers whether that is safe.
_SAYS_WHETHER = re.compile(r"\b(?:safe\w*|risk\w*|harm\w*|danger\w*|never|avoid|do not|don't|throw|toxic|poison\w*|doctor|pharmacist|vet|emergency|limit)\b", re.I)


def _asked_alike(card: dict, ask: str, kind: str) -> bool:
    """Whether an asking of the card's asks the same sort of thing as a question of this kind."""
    own = _kind(ask)
    if own == kind:
        return True
    #: What happens if a dog eats chocolate is told by the card on whether it may, and by no other sort.
    return own == ("yes or no" if kind == "what happens" else "named") and (kind not in ("yes or no", "what happens") or bool(_SAYS_WHETHER.search(card["answer"])))


#: Asked whether it does harm, where "can cats eat garlic" asks whether it is fine: yes to one is no to the other.
_OF_HARM = re.compile(r"\b(?:bad|toxic|poisonous|poison|dangerous|harmful|harm|hurt|unsafe|unhealthy|illegal|against the law)\b(?! idea)", re.I)
#: An opening that only says yes or no, or how far, and so rests on the way round it was asked.
_ANSWERS = re.compile(r"\*\*[^*.]*\b(?:yes|no|it (?:can|is|does|may)|they (?:can|are|do|may)|perhaps|usually|generally|not (?:usually|always|really))\b", re.I)


def _of_harm(text: str) -> bool:
    return bool(_OF_HARM.search(text))


@functools.lru_cache(maxsize=1)
def _exact() -> dict[int, dict]:
    """What an asking turns on, its sort and whether it is of harm, as their hash, -> its card."""
    table: dict[int, dict] = {}
    for name in ("facts", "advice", "explain"):
        for card in composer_known.cards(name):
            for ask in card.get("ask", ()):
                table.setdefault(hash((_turns_on(ask), _kind(ask), _of_harm(ask))), card)
    return table


def exact(question: str) -> dict | None:
    """The card written for this question, however it is put: "are grapes bad for my cat" is "can cats eat grapes"."""
    wanted, kind, harm = _turns_on(question), _kind(question), _of_harm(question)
    if not wanted:
        return None
    beside = "yes or no" if kind == "what happens" else "named"
    named = next((c for h in (harm, not harm) if (c := _exact().get(hash((wanted, beside, h))))), None)
    held = _exact().get(hash((wanted, kind, harm))) or _exact().get(hash((wanted, kind, not harm)))
    return held or (named if named and _asked_alike(named, "can it" if beside == "yes or no" else "", kind) else None)


def turned(question: str, text: str) -> str:
    """A card's answer as the answer to this question: the "No." to "can cats eat garlic" is a "Yes." to "is garlic bad for cats",
    and an answer that says more than that stands under the question it answers."""
    card = card_of(text)
    if card is None or not text.startswith("**"):
        return text
    asks = [ask for ask in card["ask"] if _YES_OR_NO.match(ask)]
    if not asks or not _put_otherwise(question, text, card, asks[0]):
        return text
    if _kind(question) == "yes or no" and (bare := re.match(r"\*\*(Yes|No)\.\*\*", text)):
        return f"**{'No' if bare[1] == 'Yes' else 'Yes'}.**{text[bare.end():]}"
    alike = (ask for ask in asks if _turns_on(ask) == _turns_on(question) and _of_harm(ask) == _of_harm(asks[0]))
    put = re.sub(r"\bi\b", "I", next(alike, asks[0]).rstrip(" ?"))
    return f"{put[0].upper()}{put[1:]}? {text}"


def _put_otherwise(question: str, text: str, card: dict, written_to: str) -> bool:
    """Whether a question is put another way round than the asking its card was written to, which is the first of them."""
    kind = _kind(question)
    if kind == "what happens":
        return all(_kind(ask) != kind for ask in card["ask"])
    return kind == "yes or no" and bool(_ANSWERS.match(text)) and _of_harm(written_to) != _of_harm(question)


def written_for(question: str, card: dict) -> bool:
    """Whether one of a card's askings turns on the same words as the question, and asks the same of them."""
    wanted, kind = _turns_on(question), _kind(question)
    return bool(wanted) and any(_turns_on(ask) == wanted and _asked_alike(card, ask, kind) for ask in card["ask"])


@functools.lru_cache(maxsize=1)
def _lines() -> dict[int, dict]:
    """A line of an answer, as its hash, -> the card it is from."""
    table: dict[int, dict] = {}
    for name in ("advice", "explain", "facts", "compare", "proscons"):
        for card in composer_known.cards(name):
            for text in (card.get("answer"), card.get("simple")):
                for line in (text or "").splitlines():
                    if len(line) > 12 and card.get("ask"):
                        table.setdefault(hash(line.strip()), card)
    return table


def card_of(text: str) -> dict | None:
    """The card an answer was put together from."""
    lines = _lines()
    return next((lines[key] for line in text.splitlines() if (key := hash(line.strip())) in lines), None)


def _named_elsewhere(question: str, card: dict) -> bool:
    """Whether every asking of the card names something the question does not: Scotland's capital, asked of Wales."""
    said = set(likeness.split(question))
    return all(any(likeness.is_fixed(w) and w not in said for w in likeness.split(ask)) for ask in card["ask"])


_A_FIGURE = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|dozen|hundred|thousand|million|billion|half|weeks?|months?|years?|days?|hours?|minutes?)\b", re.I)
_OF_MEASURE = re.compile(r"^(?:and |so )?how (?:old|tall|high|deep|wide|heavy|big|long|far|many|much)\b", re.I)


def _no_measure(question: str, card: dict, text: str) -> bool:
    """How old something is, answered with where it stands: no figure, from a card nobody asks a measure of."""
    return bool(_OF_MEASURE.match(question)) and not _A_FIGURE.search(text) and all(_kind(ask) in ("what", "why", "named") for ask in card["ask"])


def _a_yes_to_a_how(question: str, card: dict, text: str) -> bool:
    """"How do i read my email" opened with "usually yes", from "can my boss read my emails": that answers another question."""
    return _kind(question) != "yes or no" and bool(_ANSWERS.search(text[:200])) and all(_kind(ask) == "yes or no" for ask in card["ask"])


def stands(question: str, kind: str, text: str, loose: bool, near: bool) -> bool:
    """Whether an answer may be given to this question; `near` when it is only a card close to the words."""
    if kind in _NO_CARD:
        return True
    card = card_of(text)
    if must_be_exact(question):
        return not near and card is not None and written_for(question, card) and not composer_scope.beyond(question, card)  # `exact` finds it
    if card is None:
        return True
    if composer_scope.beyond(question, card):
        return False
    if _no_measure(question, card, text):
        return False
    if near:
        return not _named_elsewhere(question, card) and not _a_yes_to_a_how(question, card, text)
    return not (loose and _named_elsewhere(question, card))
