"""Who, where, when and which kind a card is written for (L-chat-8402).

A card answers only the person, animal, place, year, war and kind it names: CPR for a grown-up is no answer for a baby, and
the drinking age in the UK is none for Japan. A question that names another one is owned up to.
"""

from __future__ import annotations

import functools
import re

from tessellate.ai import composer_reference as reference

#: Who it is for: a card must be asked about them, since what is said of others in passing is not written for them.
_WHO = {
    "a baby": "baby|babies|infants?|newborns?", "a child": "child|children|childs|kids?|toddlers?", "a pregnancy": "pregnan(?:t|cy)",
    "breastfeeding": "breast ?feeding|breastfed", "an older person": "elderly|older (?:person|people|adults?)",
    "a dog": "dogs?|dogs|pupp(?:y|ies)", "a cat": "cats?|cats|kittens?", "a rabbit": "rabbits?|bunny", "a horse": "horses?|ponys?|ponies",
    "a hamster": "hamsters?", "a guinea pig": "guinea ?pigs?", "a bird": "budgies?|parrots?|birds?", "a tortoise": "tortoises?",
}
_ANIMALS = frozenset(name for name in _WHO if name.split()[-1] in ("dog", "cat", "rabbit", "horse", "hamster", "pig", "bird", "tortoise"))
#: A baby and a child are told apart: what is written for one is not for the other.
_WHO_RX = {name: re.compile(rf"\b(?:{said})\b", re.I) for name, said in _WHO.items()}
#: Which kind of thing: said of in the answer is enough.
_KIND_RX = {name: re.compile(rf"\b(?:{said})\b", re.I) for name, said in {
    "an electric one": "electric|evs?", "a hybrid": "hybrids?", "a diesel": "diesel", "a motorbike": "motor ?bikes?|motorcycles?",
    "an e-bike": "e[- ]?bikes?",
    "a bicycle": "bicycles?|(?<!e[- ])(?<!motor )(?<!e)(?<!motor)bikes?",
}.items()}
_WARS = ((re.compile(r"\b(?:world war (?:1|i|one)|first world war|ww1|wwi)\b", re.I), "the First World War"),
         (re.compile(r"\b(?:world war (?:2|ii|two)|second world war|ww2|wwii)\b", re.I), "the Second World War"))
_YEAR = re.compile(r"(?<![\d.£$€])\b(1[5-9]\d\d|20\d\d)\b(?![\d.]| ?(?:[a-z]*(?:metre|gram|litre|calorie)|m\b|g\b|ml\b|kg\b|km\b))", re.I)
#: A figure that changes by the week is no card's to give as today's.
_AS_OF_NOW = re.compile(r"\b(?:interest|exchange|inflation|mortgage|base|cash) rates?\b.*\b(?:right now|now|today|currently|at the moment)\b|\b(?:current|latest|today'?s) (?:\w+ )?(?:rate|price)\b", re.I)
#: A country said another way, and the names a card may use for it.
_ALSO = {"uk": "uk|united kingdom|britain|british", "britain": "uk|united kingdom|britain|british", "england": "england|english law|uk|united kingdom", "wales": "wales|uk|united kingdom",
         "scotland": "scotland|scottish", "northern ireland": "northern ireland", "usa": "usa|united states|america|the us", "america": "usa|united states|america|the us",
         "united states": "usa|united states|america|the us", "europe": "europe|european", "california": "california", "texas": "texas", "new york": "new york", "ontario": "ontario", "quebec": "quebec"}
_DEMONYMS = {"japanese": "japan", "french": "france", "german": "germany", "italian": "italy", "spanish": "spain", "chinese": "china", "indian": "india", "canadian": "canada",
             "australian": "australia", "irish": "ireland", "american": "usa", "british": "uk", "scottish": "scotland", "welsh": "wales", "dutch": "netherlands"}
#: A demonym is a place only for what differs by place: "french toast" is breakfast.
_BY_PLACE = re.compile(r"\b(?:law|laws|legal|illegal|allowed|tax|age|visa|passport|licen[cs]e|drive|driving|rent|landlord|tenant|notice)\b", re.I)


#: "Explain gravity to a child" says how to put it, not who it is about.
_LEVEL = re.compile(r"\b(?:to a (?:child|kid|\d+ year old)\b|like (?:im|i am) (?:\d+|five|a child)\b|for (?:a )?(?:child|kids?|children)$)", re.I)


@functools.lru_cache(maxsize=1)
def _places() -> re.Pattern:
    names = {n.lower().removeprefix("the ") for n in reference.countries()} - {"chad", "jordan", "georgia", "turkey", "jersey", "guinea"}
    said = sorted(names | set(_ALSO), key=len, reverse=True)
    return re.compile(rf"\b(?:{'|'.join(map(re.escape, said))}|(?<=in the )us|(?<=in )us)\b(?! pig)", re.I)


def places(question: str) -> list[str]:
    """The places a question is asked of."""
    low = question.lower().replace("u.s.", "us").replace("u.k.", "uk")
    found = ["usa" if m == "us" else m for m in _places().findall(low)]
    if _BY_PLACE.search(low):
        found += [_DEMONYMS[w] for w in re.findall(r"[a-z]+", low) if w in _DEMONYMS]
    return list(dict.fromkeys(found))


def animal(name: str) -> bool:
    return name in _ANIMALS


def _unwritten(asked: str, asks: str, whole: str) -> str:
    """Who, which war or which kind the question names and the card does not."""
    for rules, text in ((_WHO_RX.items(), asks), (((n, s) for s, n in _WARS), asks), (_KIND_RX.items(), whole)):
        for name, said in rules:
            if said.search(asked) and not said.search(text):
                return name
    return ""


def beyond(question: str, card: dict) -> str:
    """What the question names that the card is not written for, as it is said back; "" when the card covers it."""
    asked = _LEVEL.sub("", question.replace("’", "'").replace("'", ""))
    asks = " . ".join(card.get("ask", ())).replace("'", "")
    whole = f"{asks} . {card.get('answer', '')}".replace("'", "")
    if named := _unwritten(asked, asks, whole):
        return named
    for place in places(asked):
        if not re.search(rf"\b(?:{_ALSO.get(place, re.escape(place))})\b", whole, re.I):
            return place.upper() if place in ("uk", "usa") else place.title()
    for year in _YEAR.findall(asked):
        if year not in whole:
            return year
    return "today" if _AS_OF_NOW.search(asked) else ""
