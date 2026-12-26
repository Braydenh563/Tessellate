"""The written cards behind general answers: explanations, maths lessons, facts, advice, comparisons (L-chat-3671).

Each `data/general_*.json` holds cards: `ask`, the ways people ask for it, `keys`, the words that must all be there, and the
answer. A request finds a card by its words with the small ones off, singular, and with the everyday doubles made one
("biggest" is "largest"), then by the keys with almost nothing left over, then by a slipped letter. One shared word in a
longer request never finds a card: a wrong lesson is worse than none.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path

_DATA = Path(__file__).parent / "data"
_SMALL = frozenset("the a an is are was were be been what whats what's wats s of for to do does did done there it its it's my me i i'm im you your u that this some any please exactly actually really about we our us and or".split())
_SAME = {"biggest": "largest", "greatest": "largest", "tallest": "highest", "shortest": "smallest", "quickest": "fastest", "who's": "who", "whos": "who", "advantages": "pro", "disadvantages": "con", "pros": "pro", "cons": "con",
         "united": "united", "ww2": "world war 2", "wwii": "world war 2", "ww1": "world war 1", "wwi": "world war 1", "covid-19": "covid", "children": "child", "kids": "child", "people": "person", "earth's": "earth", "sun's": "sun", "mend": "fix", "repair": "fix", "begin": "start", "began": "start",
         "finish": "end", "finished": "end", "ended": "end", "started": "start", "remove": "get", "vs": "", "versus": "", "cant": "can't", "cannot": "can't"}
#: What trails the subject in a "how" or "why" question: "how do volcanoes form" is about volcanoes.
_TRAILS = re.compile(r"\s+(?:works?|form(?:ed|s)?|happens?|occurs?|made|exists?|functions?|operates?|means?|come from|comes from)$")


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")) else word


@functools.lru_cache(maxsize=4096)
def plain(text: str) -> str:
    """The words that carry the subject, in order."""
    words = re.sub(r"[^\w\s'+#-]", " ", text.lower().replace("’", "'")).split()
    kept = [_SAME.get(w, w) for w in words if w not in _SMALL]
    return " ".join(_singular(w.replace("'s", "").replace("'", "")) for w in kept if w)


@functools.lru_cache(maxsize=16)
def cards(name: str) -> tuple[dict, ...]:
    """Every card of `general_<name>.json`; none when the file is missing or damaged."""
    try:
        held = json.loads((_DATA / f"general_{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    return tuple(held["cards"] if isinstance(held, dict) else held)


@functools.lru_cache(maxsize=16)
def _index(name: str) -> dict[str, dict]:
    table: dict[str, dict] = {}
    for card in cards(name):
        for key in card["ask"] if "ask" in card else ():
            if said := plain(key):
                table.setdefault(said, card)
    return table


def asked_exactly(name: str, words: str) -> bool:
    """Whether a card is written for these very words ("the meaning of life"), so no wider rule reads them first."""
    return plain(words) in _index(name)


def find(name: str, *asked: str, over: int = 1) -> dict | None:
    """The card any of `asked` names: its words exactly, then without a trailing "work" or "form", then one slip off."""
    index = _index(name)
    said = [p for a in asked if a for p in (plain(a), plain(_TRAILS.sub("", a.lower()))) if p]
    for words in said:
        if words in index:
            return index[words]
    if keyed := next((c for words in said if (c := _by_keys(name, frozenset(words.split()), over))), None):
        return keyed
    from rapidfuzz import fuzz, process

    for words in said:
        if len(words) >= 7 and (near := process.extractOne(words, index.keys(), scorer=fuzz.ratio, score_cutoff=91)):
            if len(near[0].split()) == len(words.split()) and _one_slip(words, near[0]):
                return index[near[0]]
    return None


#: Words of asking that say nothing of the subject: they do not count as left over.
_ASKING = frozenset("how why when where which who can could should would do get make good better best well way tip advice help need want explain tell teach know understand handle deal new more keep stop start on in at with from by if so when me like".split())


@functools.lru_cache(maxsize=16)
def _keyed(name: str) -> tuple[tuple[frozenset, dict], ...]:
    return tuple((frozenset(w for k in card["keys"] for w in plain(k).split()), card) for card in cards(name) if card.get("keys"))


def _met(key: str, word: str) -> bool:
    """A key is the word or, from four letters, its stem: "procrastinat" is met by "procrastinating", "star" never by "start"."""
    return word == key or len(key) > 3 and word.startswith(key) and not (len(key) < 6 and len(word) == len(key) + 1 and word[-1] not in "sdey")


def _left(keys: frozenset, words: frozenset) -> int | None:
    """How many words of the subject are over once every key is met; None when a key is not."""
    met = {w for w in words if any(_met(k, w) for k in keys)}
    return len(words - met - _ASKING) if keys and all(any(_met(k, w) for w in met) for k in keys) else None


def _by_keys(name: str, words: frozenset, over: int = 1) -> dict | None:
    """The card whose every key is in the request, the fullest match first, with at most `over` words of the subject left."""
    fits = [(len(keys), -left, card) for keys, card in _keyed(name) if (left := _left(keys, words)) is not None and left <= over - (len(keys) == 1)]
    best = max((fit[:2] for fit in fits), default=None)
    top = [fit[2] for fit in fits if fit[:2] == best]
    return top[0] if len(top) == 1 else None


def _one_slip(a: str, b: str) -> bool:
    """The two differ in the letters of one longer word, and that word is no English word of its own ("effect", "affect")."""
    from tessellate.ai.variants import is_english

    off = [x for x, y in zip(a.split(), b.split()) if x != y]
    return len(off) == 1 and len(off[0]) > 4 and off[0].isalpha() and not is_english(off[0])
