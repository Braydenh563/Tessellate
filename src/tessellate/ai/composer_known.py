"""The written cards behind general answers: explanations, maths lessons, facts, advice, comparisons (L-chat-8402).

Each `data/general_*.json` holds cards: `ask`, the ways people ask for it, `keys`, the words that must all be there, and the
answer. A request finds a card by its words with the small ones off, singular, and with the everyday doubles made one
("biggest" is "largest"), then by the keys with almost nothing left over, then by a slipped letter. One shared word in a
longer request never finds a card: a wrong lesson is worse than none.
"""

from __future__ import annotations

import functools
import json
import math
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
    return next((c for words in said if (c := _by_words(name, frozenset(map(_stem, words.split()))))), None) or _slipped(name, said)


def naming(name: str, thing: str) -> list[dict]:
    """Every card whose own askings name `thing`: "octopuses" finds how many hearts an octopus has."""
    wanted = frozenset(map(_stem, plain(thing).split()))
    return [card for card in cards(name) if wanted and any(wanted <= frozenset(map(_stem, plain(ask).split())) for ask in card["ask"])]


def _slipped(name: str, said: list[str]) -> dict | None:
    """The card an asking names but for one letter."""
    index = _index(name)
    from rapidfuzz import fuzz, process

    for words in said:
        if len(words) >= 7 and (near := process.extractOne(words, index.keys(), scorer=fuzz.ratio, score_cutoff=91)):
            if len(near[0].split()) == len(words.split()) and _one_slip(words, near[0]):
                return index[near[0]]
    return None


#: Words of asking that say nothing of the subject: they do not count as left over.
ASKING = frozenset("how why when where which who can could should would do get make good better best well way tip advice help need want explain tell teach know understand handle deal new more keep stop start on in at with from by if so when me like".split())


@functools.lru_cache(maxsize=16)
def _keyed(name: str) -> tuple[tuple[frozenset, dict], ...]:
    return tuple((frozenset(w for k in card["keys"] for w in plain(k).split()), card) for card in cards(name) if card.get("keys"))


def _met(key: str, word: str) -> bool:
    """A key is the word or, from four letters, its stem: "procrastinat" is met by "procrastinating", "star" never by "start"."""
    return word == key or len(key) > 3 and word.startswith(key) and not (len(key) < 6 and len(word) == len(key) + 1 and word[-1] not in "sdey") and word != f"{key}er"


def _left(keys: frozenset, words: frozenset) -> int | None:
    """How many words of the subject are over once every key is met; None when a key is not."""
    met = {w for w in words if any(_met(k, w) for k in keys)}
    return len(words - met - ASKING) if keys and all(any(_met(k, w) for w in met) for k in keys) else None


def _by_keys(name: str, words: frozenset, over: int = 1) -> dict | None:
    """The card whose every key is in the request, the fullest match first, with at most `over` words of the subject left."""
    fits = [(len(keys), -left, card) for keys, card in _keyed(name) if (left := _left(keys, words)) is not None and left <= over - (len(keys) == 1)]
    best = max((fit[:2] for fit in fits), default=None)
    top = [fit[2] for fit in fits if fit[:2] == best]
    return top[0] if len(top) == 1 else None


#: Everyday words for one trouble or act.
_ALIKE = {"unblock": "block", "clog": "block", "unclog": "block", "ache": "hurt", "sore": "hurt", "pain": "hurt", "painful": "hurt", "rose": "rise", "bitten": "bite", "broke": "break", "broken": "break", "bust": "break",
          "stuck": "jam", "remov": "get", "loud": "noisy", "pc": "computer", "lap top": "laptop", "mobile": "phone", "cellphone": "phone", "film": "movie", "dad": "father", "mum": "mother", "mom": "mother", "tired": "sleepy", "won't": "not", "wont": "not", "isnt": "not", "didnt": "not", "doesnt": "not", "dont": "not"}


def _stem(word: str) -> str:
    """"rising", "rise" and "rises" as one: only to compare two askings, never shown."""
    word = _ALIKE.get(word, word)
    for tail in ("ing", "ed", "es", "e"):
        if word.endswith(tail) and len(word) - len(tail) > 2:
            cut = word[: -len(tail)]
            cut = cut[:-1] if tail in ("ing", "ed") and len(cut) > 3 and cut[-1] == cut[-2] and cut[-1] not in "ls" else cut
            return _ALIKE.get(cut, cut)
    return word


@functools.lru_cache(maxsize=16)
def _phrases(name: str) -> dict[str, tuple[tuple[frozenset, int], ...]]:
    """word -> the askings that hold it, each with its card's place."""
    table: dict[str, list] = {}
    asking = {_stem(w) for w in ASKING}
    for at, card in enumerate(cards(name)):
        for ask in {plain(a) for a in card.get("ask", ())}:
            held = frozenset(map(_stem, ask.split())) - asking
            for word in held if len(held) > 1 else ():
                table.setdefault(word, []).append((held, at))
    return {word: tuple(rows) for word, rows in table.items()}


def _by_words(name: str, words: frozenset) -> dict | None:
    """The card with an asking whose every word is said, in whatever form, with at most one more word that is about the same
    size of subject ("get red wine out of my carpet"). Two cards that fit as well as each other are no answer."""
    said = words - {_stem(w) for w in ASKING}
    index = _phrases(name)
    fits = {(len(held), at) for word in said for held, at in index.get(word, ()) if held <= said and len(said - held) <= (len(held) > 1 and len(said) > 2) and not any(w == "not" or w[0].isdigit() for w in said - held)}  # a figure left over is a sum to work out
    top = {at for size, at in fits if size == max(s for s, _ in fits)}
    return cards(name)[top.pop()] if len(top) == 1 else None


#: Words that fill a long question out and say nothing of its subject ("cook rice without it going mushy").
_FILL = frozenset(map(_stem, ASKING)) | frozenset(map(_stem, "much many long often without going go it can not come into after before work out have has them they up off just am ever while".split()))
_FIGURE = re.compile(r"\b\d+(?:[.,]\d+)?\s?(?:kg|g|lbs?|oz|ml|l|cm|mm|m|km|mins?|minutes?|hours?|hrs?)?\b")


def _telling(text: str) -> frozenset:
    return frozenset(_stem(w) for w in plain(_FIGURE.sub(" ", text)).split()) - _FILL


@functools.lru_cache(maxsize=4)
def _weighed(names: tuple[str, ...]) -> tuple[list[tuple[dict, list[frozenset]]], dict[str, set[int]]]:
    """Each card with the telling words of its askings, and where every word is held."""
    held = [(card, [w for a in card.get("ask", ()) if (w := _telling(a))]) for name in names for card in cards(name)]
    where: dict[str, set[int]] = {}
    for at, (_, asks) in enumerate(held):
        for word in frozenset().union(*asks):
            where.setdefault(word, set()).add(at)
    return held, where


def nearest(question: str, *names: str) -> tuple[dict, bool] | None:
    """The card whose askings hold most of what a question says, and whether they hold all of it. A word counts for more the
    fewer cards use it, one that no card uses counts most, and two cards about as near are no answer. Measured by hiding each
    of 6,386 askings in turn: four in five of the cards it then found were the hidden asking's own (2026-12-26)."""
    said = _telling(question)
    held, where = _weighed(names)

    def weight(words: frozenset) -> float:
        return sum(math.log((len(held) + 1) / (len(where.get(w, ())) + 0.5)) for w in words)

    whole = weight(said)
    fits = []
    for at in frozenset().union(*(where.get(w, ()) for w in said)):
        asks = held[at][1]
        covered = weight(said & frozenset().union(*asks)) / whole
        alike = max(2 * weight(said & ask) / (whole + weight(ask)) for ask in asks)
        fits.append((covered + alike, covered, alike, at))
    fits.sort(reverse=True)
    if not fits or fits[0][1] < 0.66 or fits[0][2] < 0.66 or len(fits) > 1 and fits[0][0] - fits[1][0] < 0.08:
        return None
    return held[fits[0][3]][0], fits[0][1] > 0.99


def _one_slip(a: str, b: str) -> bool:
    """The two differ in the letters of one longer word, and that word is no English word of its own ("effect", "affect")."""
    from tessellate.ai.variants import is_english

    off = [x for x, y in zip(a.split(), b.split()) if x != y]
    return len(off) == 1 and len(off[0]) > 4 and off[0].isalpha() and not is_english(off[0])
