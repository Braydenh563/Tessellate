"""The written cards behind general answers: explanations, maths lessons, facts, advice, comparisons (L-chat-8402).

Each `data/general_*.json` holds cards: `ask`, the ways people ask for it, `keys`, the words that must all be there, and the
answer. A request finds a card by its words with the small ones off, singular, and with the everyday doubles made one
("biggest" is "largest"), then by the keys with almost nothing left over, then by a slipped letter. One shared word in a
longer request never finds a card: a wrong lesson is worse than none.
"""

from __future__ import annotations

import functools
import json
import re
import sys
from array import array
from pathlib import Path

from tessellate.ai import common_words, composer_words_alike as likeness
from tessellate.core import text_memo

_DATA = Path(__file__).parent / "data"
_SMALL = frozenset("the a an is are was were be been what whats what's wats s of for to do does did done there it its it's my me i i'm im you your u that this some any please exactly actually really about we our us and or".split())
_SAME = {"biggest": "largest", "greatest": "largest", "tallest": "highest", "shortest": "smallest", "quickest": "fastest", "who's": "who", "whos": "who", "advantages": "pro", "disadvantages": "con", "pros": "pro", "cons": "con",
         "united": "united", "ww2": "world war 2", "wwii": "world war 2", "ww1": "world war 1", "wwi": "world war 1", "covid-19": "covid", "children": "child", "kids": "child", "people": "person", "earth's": "earth", "sun's": "sun", "mend": "fix", "repair": "fix", "begin": "start", "began": "start",
         "finish": "end", "finished": "end", "ended": "end", "started": "start", "remove": "get", "vs": "", "versus": "", "cant": "can't", "cannot": "can't"}
#: What trails the subject in a "how" or "why" question: "how do volcanoes form" is about volcanoes.
_TRAILS = re.compile(r"\s+(?:works?|form(?:ed|s)?|happens?|occurs?|made|exists?|functions?|operates?|means?|come from|comes from)$")


#: One of them ends in "ie", not "y".
_IN_IE = frozenset("movies cookies brownies selfies zombies calories hoodies smoothies rookies genies veggies newbies goalies birdies series species".split())


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies") and word not in _IN_IE:
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")) else word


def _said(text: str) -> str:
    """The words that carry the subject, in order."""
    words = re.sub(r"[^\w\s'+#-]", " ", text.lower().replace("’", "'")).split()
    kept = [_SAME.get(w, w) for w in words if w not in _SMALL]
    return " ".join(_singular(w.replace("'s", "").replace("'", "")) for w in kept if w)


#: Memoised for what is typed; an index reads every card through `_said`, which would only push the typed ones out.
plain = text_memo.lru(4096)(_said)


@functools.lru_cache(maxsize=16)
def cards(name: str) -> tuple[dict, ...]:
    """Every card of `general_<name>.json`; none when the file is missing or damaged."""
    try:
        held = json.loads((_DATA / f"general_{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    return tuple(held["cards"] if isinstance(held, dict) else held)


@functools.lru_cache(maxsize=1)
def idioms() -> dict[str, str]:
    """Common sayings and what each means."""
    return json.loads((_DATA / "general_idioms.json").read_text(encoding="utf-8"))["idioms"]


@functools.lru_cache(maxsize=1)
def _sayings() -> list[tuple[str, tuple[str, ...]]]:
    return sorted(((said, tuple(_stem(w) for w in said.split())) for said in idioms()), key=lambda pair: -len(pair[0]))


def idiom(text: str) -> tuple[str, str] | None:
    """The longest saying a text holds, whatever the ending of its verb ("burning the candle"), and its meaning."""
    said = tuple(_stem(w) for w in re.sub(r"[^a-z' -]", " ", text.lower().replace("’", "'")).split())
    for name, words in _sayings():
        if any(said[i:i + len(words)] == words for i in range(len(said) - len(words) + 1)):
            return name, idioms()[name]
    return None


@functools.lru_cache(maxsize=16)
def _index(name: str) -> dict[str, dict]:
    table: dict[str, dict] = {}
    for card in cards(name):
        for key in card["ask"] if "ask" in card else ():
            if said := _said(key):
                table.setdefault(said, card)
    return table


def asked_exactly(name: str, words: str) -> bool:
    """Whether a card is written for these very words ("the meaning of life"), so no wider rule reads them first."""
    return plain(words) in _index(name)


@text_memo.lru(2048)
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


def _worded(text: str) -> tuple[str, ...]:
    """The words of an asking, with the small ones that change nothing left out."""
    low = re.sub(r"^(?:what(?:'?s| is| are)|please) ", "", text.lower().replace("\u2019", "'").strip())
    low = re.sub(r"^how (?:do|can|should|would|could) (?:i|you|we) ", "how to ", low)
    return tuple(w for w in re.findall(r"[a-z0-9']+", low) if w not in ("a", "an", "the", "my", "i", "is"))


def written(name: str, text: str) -> dict | None:
    """The card one of whose askings is this text word for word, but for an article or "my": "what do I need to do today" is
    never "what to do today"."""
    words = _worded(text)
    card = _written(name).get(hash(words))
    return card if card and any(_worded(asking) == words for asking in card["ask"]) else None


@functools.lru_cache(maxsize=4)
def _written(name: str) -> dict[int, dict]:
    """An asking's words, as their hash, -> its card: the words themselves are in the card already."""
    table: dict[int, dict] = {}
    for card in cards(name):
        for asking in card.get("ask", ()):
            table.setdefault(hash(_worded(asking)), card)
    return table


@functools.lru_cache(maxsize=1)
def prose() -> frozenset[str]:
    """Every word the cards' answers use: written with care, so one of them typed in a question is no slip."""
    return frozenset(w for name in ("advice", "explain") for card in cards(name) for w in re.findall(r"[^\W\d_]{3,}", card["answer"].lower()))


@functools.lru_cache(maxsize=1)
def names() -> frozenset[str]:
    """The names among them: written with a capital inside a sentence."""
    return frozenset(w.lower() for name in ("advice", "explain") for card in cards(name) for w in re.findall(r"(?<=[a-z,] )[A-Z][a-z]{2,}", card["answer"]))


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


def _keys(card: dict) -> frozenset[str]:
    """The words a card cannot do without."""
    return frozenset(w for k in card.get("keys", ()) for w in plain(k).split())


#: Endings that are words too: "friend" is in "friendship", where "butter" is not in "buttermilk".
_ENDINGS = frozenset({"able", "less", "ship", "ally", "ingly"})


def _met(key: str, word: str) -> bool:
    """A key is the word or, from four letters, its stem: "procrastinat" is met by "procrastinating", "star" never by "start"."""
    tail = word[len(key):]
    if len(tail) > 3 and tail in common_words.WORDS and tail not in _ENDINGS:
        return False
    return word == key or len(key) > 3 and word.startswith(key) and not (len(key) < 6 and len(word) == len(key) + 1 and word[-1] not in "sdey") and word != f"{key}er"


@functools.lru_cache(maxsize=16)
def _by_key(name: str) -> dict[str, array]:
    """key -> the places of the cards that need it: a card is looked at only when one of its keys is said."""
    table: dict[str, array] = {}
    for at, card in enumerate(cards(name)):
        for key in {w for k in card.get("keys", ()) for w in _said(k).split()}:
            table.setdefault(sys.intern(key), array("H")).append(at)
    return table


def _said_by(index: dict, words: frozenset) -> dict[str, set[str]]:
    """Each key said, with the words that say it: a key is always a word's own beginning."""
    met: dict[str, set[str]] = {}
    for word in words:
        for key in (word[:end] for end in range(1, len(word) + 1)):
            if key in index and _met(key, word):
                met.setdefault(key, set()).add(word)
    return met


def _by_keys(name: str, words: frozenset, over: int = 1) -> dict | None:
    """The card whose every key is in the request, the fullest match first, with at most `over` words of the subject left."""
    index = _by_key(name)
    met = _said_by(index, words)
    fits, held = [], cards(name)
    for at in dict.fromkeys(at for key in met for at in index[key]):
        card = held[at]
        keys = _keys(card)
        if keys <= met.keys() and (left := len(words - ASKING - set().union(*(met[key] for key in keys)))) <= over - (len(keys) == 1):
            fits.append((len(keys), -left, card))
    best = max((fit[:2] for fit in fits), default=None)
    top = [fit[2] for fit in fits if fit[:2] == best]
    return top[0] if len(top) == 1 else None


#: Everyday words for one trouble or act.
_ALIKE = {"unblock": "block", "clog": "block", "unclog": "block", "ache": "hurt", "sore": "hurt", "pain": "hurt", "painful": "hurt", "rose": "rise", "bitten": "bite", "broke": "break", "broken": "break", "bust": "break",
          "stuck": "jam", "remov": "get", "loud": "noisy", "pc": "computer", "lap top": "laptop", "mobile": "phone", "cellphone": "phone", "film": "movie", "dad": "father", "mum": "mother", "mom": "mother", "tired": "sleepy", "won't": "not", "wont": "not", "isnt": "not", "didnt": "not", "doesnt": "not", "dont": "not"}


def kept_by_keys(goal: str) -> dict | None:
    """The card every one of whose telling words a goal says ("declutter the garage", "a surprise for our anniversary"), whatever else it adds.
    The first of them is what is to be done: painting a shed is not keeping its tools."""
    words = [_stem(w) for w in plain(goal).split()]
    card, said = _by_keys("advice", frozenset(words), over=6), [w for w in words if w not in ASKING]
    return card if card and said and any(_met(k, said[0]) for key in card["keys"] for k in plain(key).split()) else None


def _stem(word: str) -> str:
    """"rising", "rise" and "rises" as one: only to compare two askings, never shown."""
    word = _ALIKE.get(word, word)
    for tail in ("ing", "ed", "es", "e"):
        if word.endswith(tail) and len(word) - len(tail) > 2:
            cut = word[: -len(tail)]
            cut = cut[:-1] if tail in ("ing", "ed") and len(cut) > 3 and cut[-1] == cut[-2] and cut[-1] not in "ls" else cut
            return _ALIKE.get(cut, cut)
    return word


def _told(ask: str, asking: set[str]) -> frozenset[str]:
    """An asking's telling words, each in one form."""
    return frozenset(map(_stem, _said(ask).split())) - asking


@functools.lru_cache(maxsize=16)
def _phrases(name: str) -> dict[str, array]:
    """word -> the places of the cards with an asking that holds it."""
    table: dict[str, array] = {}
    asking = {_stem(w) for w in ASKING}
    for at, card in enumerate(cards(name)):
        held = (_told(ask, asking) for ask in card.get("ask", ()))
        for word in {w for words in held if len(words) > 1 for w in words}:
            table.setdefault(sys.intern(word), array("H")).append(at)
    return table


def _covers(held: frozenset, said: frozenset) -> bool:
    """The asking's words are all said, and at most one more; a figure left over is a sum to work out."""
    over = said - held
    return len(held) > 1 and held <= said and len(over) <= (len(said) > 2) and not any(w == "not" or w[0].isdigit() for w in over)


def _by_words(name: str, words: frozenset) -> dict | None:
    """The card with an asking whose every word is said, in whatever form, with at most one more word that is about the same
    size of subject ("get red wine out of my carpet"). Two cards that fit as well as each other are no answer."""
    asking = {_stem(w) for w in ASKING}
    said = words - asking
    index, cards_ = _phrases(name), cards(name)
    fits = set()
    for at in {at for word in said for at in index.get(word, ())}:
        for held in (_told(ask, asking) for ask in cards_[at].get("ask", ())):
            if _covers(held, said):
                fits.add((len(held), at))
    top = {at for size, at in fits if size == max(s for s, _ in fits)}
    return cards_[top.pop()] if len(top) == 1 else None


#: The cards a question put in other words can be answered from.
_ANSWERS = ("advice", "explain", "facts")
#: From here up an asking is the question in other words; between the two it is only the nearest there is. Measured on 560 asks
#: with their right answers written out (2026-12-26): 9 in 10 right above the first, half of them between.
_THE_SAME = 0.63
_NEAR = 0.5
#: The least of a question the nearest card may hold.
_HELD = 0.45
#: So near in meaning that a word the card lacks ("plays loud music" of a noisy neighbour) does not rule it out for a trouble of theirs, with its name said first.
_VERY_NEAR = 0.66
_A_TROUBLE = re.compile(r"(?:my|our) \w", re.I)


@functools.lru_cache(maxsize=1)
def _askings() -> tuple[list[dict], likeness.Askings]:
    held = [card for name in _ANSWERS for card in cards(name) if card.get("ask")]
    return held, likeness.Askings([ask for card in held for ask in card["ask"]], [at for at, card in enumerate(held) for _ in card["ask"]])


likeness.WARMED.append(_askings)


#: One asking said another way round, whatever it is about.
_TURNS = (
    (re.compile(r"^(?:(?:can|could) you )?(?:please )?remind me (?=(?:why|how|what) (?:the|an?|do|does|did|is|are|was|were|[a-z]+ (?:is|are|works?|happens?)\b))", re.I), ""),
    (re.compile(r"^how ((?!to\b|do|come\b|many\b|much\b|long\b)[a-z]+(?: [a-z]+){0,3}?) works?$", re.I), r"how does \1 work"),
    (re.compile(r"^(?:what|which) year did (?:the )?(.+?) come out\b", re.I), r"when was the \1 released"),
    (re.compile(r"^i (?:really |just |honestly )*(?:don'?t|do not) know (what|how|where|which|who|when) to\b", re.I), r"\1 should i"),
    (re.compile(r"^(?:is it|would it be) better to\b|^am i better off\b", re.I), "should i"),
    (re.compile(r"^(?:help )?there(?:'?s| is| are) (?:an? |some )?(\w+)\b.*\bhelp$", re.I), r"how to get rid of \1"),
)
#: What the asked thing is in or on, whom it is for, and how much of it there is: a card on the thing itself still answers.
_WHERE_IT_IS = re.compile(r"\b(?:(?:(?<=out )of|from|off) (?:a |an |the |my |our )?(?:\w+ )?\w+|(?:in|at|on|around|under) (?:the|my|our) (?:flat|house|home|apartment|kitchen|garden|bathroom|bedroom|room|car|office|code|script|yard|loft|shed|balcony|wall)s?\b|who (?:likes|loves|enjoys|is into|hates)\b.*)\W*$", re.I)
_HOW_MUCH_OF_IT = re.compile(r"(?<=\w) (?:for )?\d+(?:[.,]\d+)? ?(?:kg|g|lbs?|oz|ml|l|cm|mm|m)\b", re.I)


#: When it happens: no card turns on it.
_WHEN_IT_IS = re.compile(r"\s+(?:(?:by|at|before|after|around) (?:lunch(?:time)?|dinner(?:time)?|bedtime|midday|noon|night|midnight|\d{1,2}(?::\d\d)? ?(?:am|pm)?)|(?:at night|(?:every|all|each) (?:single )?(?:night|day|morning|evening|time|week))|all (?:through|over) the \w+)\b", re.I)


def turned(question: str) -> str:
    for said, other in _TURNS:
        question = said.sub(other, question)
    return question


#: A child of theirs, by any name: what is so of one is so of the other, unless a card is on just that one.
_A_CHILD = re.compile(r"(?<=\bmy )(?:(?:little|\d+[- ]year[- ]old|two|three|four|five|teenage) )?(?:son|daughter|kid|little one|boy|girl)\b", re.I)
#: How it must not turn out, and how fast it goes: said of any way to do it.
_HOW_IT_GOES = re.compile(r"\s+(?:without (?:it|them|him|her|the \w+) [\w ]+|so (?:fast|quickly|soon|badly|often))$", re.I)


def _bare(question: str) -> str:
    question = _A_CHILD.sub("child", question)
    said = _HOW_MUCH_OF_IT.sub("", question) if re.match(r"how (?:long|to|do|should)\b", question) else question
    cut = _WHERE_IT_IS.sub("", _HOW_IT_GOES.sub("", _WHEN_IT_IS.sub("", said).strip(" ?.!"))).strip()
    return cut if len(cut.split()) > 2 else said


def _ranked(question: str) -> list[tuple[likeness.Fit, dict]]:
    """The cards likest to a question, the best first."""
    held, askings = _askings()
    fits = askings.rank(question)
    #: "how do i keep my bike from getting nicked" is after how to lock it, not what to do once it is gone.
    does = 0.1 if likeness.wants(question) == "how to" else 0.0
    fits[:4] = sorted((askings.widened(question, fit) for fit in fits[:4]), key=lambda fit: -fit.score - does * held[askings.group[fit.at]]["ask"][0].startswith("how to "))
    return [(fit, held[askings.group[fit.at]]) for fit in fits]


#: Two things weighed: a card on one of them, or on one of them and another, is not about them.
_A_PAIR = re.compile(r"\b(?:difference|vs|versus|or|compare|than)\b", re.I)


#: "is everything packed" is not "how to fit everything in one bag": a question of a word or two is a card's only when it says most of the asking.
_MOSTLY = 0.6


def _only_touches(question: str, fit: likeness.Fit) -> bool:
    """Whether a question of a word or two leaves out most of what the asking says, or the word it turns on ("get rid of the old stuff", an old computer)."""
    told = [w for w in likeness.split(question) if not likeness.is_small(w)]
    if len(told) > 2:
        return False
    askings = _askings()[1]
    asking = [w for w in askings.words(fit.at) if not likeness.is_small(w)]
    return fit.held < _MOSTLY or bool(asking) and not askings.says(told, max(asking, key=askings.weight))


def _the_same(question: str, fit: likeness.Fit, card: dict) -> bool:
    """Whether a card's asking is this question in other words. A figure it does not have is a sum to work out, and a word that
    says much and is nowhere in the card is a different subject."""
    if fit.score < _THE_SAME or _only_touches(question, fit):
        return False
    if _told_at_length(question, fit, card):
        return True
    left = _left_over(fit, card)
    if any(likeness.is_fixed(w) for w in left) or left and _A_PAIR.search(question):
        return False
    return fit.said >= (0.7 if left else 0.55) and all(w in common_words.WORDS for w in left)


#: An asking said whole inside a longer question, and a question that near it.
_WHOLE, _WITH_MORE = 0.95, 0.75


def _told_at_length(question: str, fit: likeness.Fit, card: dict) -> bool:
    """"Is it safe to eat chicken that's been out on the counter overnight" says all of "chicken left out overnight", and how it came
    about: the rest is the story, not another subject. An asking of one telling word is no such thing, nor is a pair weighed, nor one
    that lacks what the question is of ("the exchange rate for yen")."""
    if fit.held < _WHOLE or fit.score < _WITH_MORE or _A_PAIR.search(question):
        return False
    if (doing := _TO_DO.match(question)) and doing[1].lower() in fit.missing or any(w[0].isdigit() for w in fit.missing):
        return False
    askings = _askings()[1]
    of = max((w for w in likeness.split(question) if not likeness.is_small(w)), key=askings.weight, default="")
    return of not in _left_over(fit, card) and sum(not likeness.is_small(w) for w in askings.words(fit.at)) > 1


def _left_over(fit: likeness.Fit, card: dict) -> list[str]:
    """The telling words of a question that a card says nothing like, in its askings or its answer."""
    said = set(likeness.split(" ".join([*card["ask"], card["answer"]])))
    return [w for w in fit.missing if w not in said]


@text_memo.lru(256)
def nearest(question: str) -> tuple[dict, bool, bool] | None:
    """The card nearest to a question, whether it is the question in other words, and whether it holds every word that tells;
    None when nothing is near."""
    question = turned(question)
    found = _nearest(question)
    if not (found and found[1]) and (bare := _bare(question)) != question and (other := _nearest(bare)) and (other[1] or not found):
        return other[0], other[1], False
    return found


_TO_DO = re.compile(r"^(?:how (?:to|do i|do you|can i|can you|should i)|can (?:i|you)) (\w+)", re.I)


def _too_little(question: str, telling: list[str]) -> bool:
    """"I love you", "thanks", "the leak": one word that tells is no question, unless a card is written for it (`written`).
    Nor is a person's name: "who is Sam" is not the card on "Sam and I"."""
    return len(telling) < 2 and (all(w in common_words.WORDS or w in likeness.names() for w in telling) or bool(re.search(rf"\b(?:the|that|this) {re.escape(telling[0])}\b", question)))


def _nearest(question: str) -> tuple[dict, bool, bool] | None:
    telling = [w for w in likeness.split(question) if not likeness.is_small(w)]
    if _too_little(question, telling):
        return None
    fits = _ranked(question)
    if not fits or fits[0][0].score < _NEAR:
        return None
    if found := next(((card, True, not fit.missing or _told_at_length(question, fit, card)) for fit, card in fits[:3] if _the_same(question, fit, card)), None):
        return found
    fit, card = fits[0]
    left = _left_over(fit, card)
    return None if fit.said < _HELD or any(map(likeness.is_fixed, left)) or _turns_on(question, telling, fit, left) else (card, False, False)


def _turns_on(question: str, telling: list[str], fit: likeness.Fit, left) -> bool:  # noqa: ANN001
    """Whether what the card lacks is the very thing the question is about."""
    #: What is to be done is the question: roasting a chicken in an air fryer is not cleaning one.
    if (doing := _TO_DO.match(question)) and doing[1].lower() in fit.missing:
        return True
    if likeness.wants(question) in ("number", "safe", "name", "normal") and left:  # how heavy the earth is says nothing of the ocean
        return True
    return not (fit.score >= _VERY_NEAR and _A_TROUBLE.match(question)) and max(telling, key=_askings()[1].weight, default="") in left


def clearly(question: str) -> tuple[dict, bool, bool] | None:
    """The card that is this question in other words, or None."""
    found = nearest(question)
    return found if found and found[1] else None


def names_in(text: str) -> bool:
    """A person's name is said ("tom burnt the dinner"), so it may be a story of theirs."""
    return any(w in likeness.names() and w not in common_words.WORDS and w not in _asked_words() for w in re.findall(r"[a-z]+", text.lower()))


@functools.lru_cache(maxsize=1)
def _asked_words() -> frozenset[str]:
    """Words a card is asked with ("wifi"), which are no one's name."""
    return frozenset(w for name in _ANSWERS for card in cards(name) for ask in card["ask"] for w in re.findall(r"[a-z]+", ask.lower()))


def titled(ask: str) -> str:
    """An asking as a line to press: a capital first, and "I" where it is one."""
    said = re.sub(r"\bi\b", "I", ask)
    return said[:1].upper() + said[1:]


def _stems(text: str) -> frozenset[str]:
    return frozenset(map(_stem, re.findall(r"[a-z]+", text.lower())))


def _foods(text: str) -> frozenset[str]:
    """The words of a text with "carrots" and "carrot" as one, and spring onions as no onion."""
    return frozenset(_stem(w.rstrip("s")) for w in re.findall(r"[a-z]+", text.lower().replace("spring onion", "springonion")))


#: What a dish is made round: without it there is no dish.
_MAINS = _foods("beef chicken lamb fish prawns mussels squid tofu sushi meatballs steak chilli burgers bolognese")


def _held(items: list, words) -> int:  # noqa: ANN001
    """How many of the things are among the words."""
    return sum(any(w in words for w in item) for item in items)


#: A tin or a bag that a dish is planned round: a recipe that leaves it out is not the answer.
_STAPLES = _foods("chickpeas lentils beans rice pasta noodles potatoes")


def written_so(phrase: str) -> bool:
    """Whether a recipe writes these words together ("soy sauce"): one thing, not two."""
    return any(phrase in card["answer"].lower() for card in cards("advice"))


def _no_use(name: frozenset, method: frozenset, wanted: list) -> bool:
    """A beef stew is no use to someone with no beef, nor a recipe that leaves out the tin the dish was to be planned round."""
    return any(main in name for main in _MAINS if not _held(wanted, {main})) or any(item & _STAPLES and not item & method for item in wanted)


def dish_from(items: list[str]) -> tuple[dict, int] | None:
    """The recipe that uses most of what there is in the kitchen, and how many of the things it uses."""
    wanted = [_foods(item) for item in items]
    fits = []
    for card in (c for c in cards("advice") if c["ask"][0].startswith(("how to make ", "how to cook "))):
        name, method = _foods(card["ask"][0]), _foods(card["answer"])
        if _no_use(name, method, wanted):
            continue
        if used := _held(wanted, method):
            fits.append((used, _held(wanted, name), card))
    best = max(fits, key=lambda fit: fit[:2], default=None)
    return (best[2], best[0]) if best and best[0] > 1 and (best[1] and best[0] * 2 >= len(items) or best[0] * 4 >= len(items) * 3) else None


def nearby(question: str) -> list[dict]:
    """Up to three cards that share the most with a question none of them answers: to be offered, never given as its answer."""
    return [card for fit, card in _ranked(question)[:3] if fit.score > 0.42]


#: From here a card is on the same thing as the one that answered: apples after grapes, no floor after a tap.
_BESIDE = 0.59


def beside(question: str) -> list[dict]:
    """Up to three cards next to the one that answers `question`, to be asked next."""
    return [card for fit, card in _ranked(question)[1:8] if fit.score >= _BESIDE]


def _one_slip(a: str, b: str) -> bool:
    """The two differ in the letters of one longer word, and that word is no English word of its own ("effect", "affect")."""
    from tessellate.ai.variants import is_english

    off = [x for x, y in zip(a.split(), b.split()) if x != y]
    return len(off) == 1 and len(off[0]) > 4 and off[0].isalpha() and not is_english(off[0])


# --- a trouble told, not asked in a card's words ------------------------------------------------

#: Words that change the form and not the thing, for reading a told trouble.
_TOLD_AS = {"burnt": "burn", "stung": "sting", "bitten": "bite", "swollen": "swell", "swelling": "swell", "sank": "sink", "sunk": "sink", "froze": "freeze", "frozen": "freeze", "leaking": "leak", "leaks": "leak", "wont": "not", "won't": "not",
            "cant": "not", "can't": "not", "doesnt": "not", "doesn't": "not", "isnt": "not", "isn't": "not", "broke": "break", "broken": "break", "woke": "wake", "waking": "wake", "ran": "run", "lost": "lose", "cut": "cut", "stuck": "stick"}
#: From here the asking said inside a longer question covers enough of it to be what it is about.
_COVERS = 0.45


def _told_stems(text: str) -> frozenset[str]:
    words = re.findall(r"[a-z0-9']+", text.lower().replace("\u2019", "'"))
    return frozenset(_stem(_TOLD_AS.get(w, w.replace("'", ""))) for w in words if not likeness.is_small(w.replace("'", "")) or w.replace("'", "") in ("wont", "cant"))


@functools.lru_cache(maxsize=1)
def _cued() -> tuple[tuple[tuple[re.Pattern, ...], dict], ...]:
    return tuple((tuple(re.compile(rf"\b(?:{group})", re.I) for group in card["when"]), card) for name in _ANSWERS for card in cards(name) if card.get("when"))


def cued(question: str) -> dict | None:
    """The card every one of whose `when` cues the question says: the one with most cues, then most said by them. "radiator
    upstairs is cold at the top" says "radiator", "cold", "top", however the rest of it runs."""
    low = question.lower().replace("\u2019", "'")
    best: tuple[tuple[int, int], dict] | None = None
    for cues, card in _cued():
        found = [cue.search(low) for cue in cues]
        if all(found) and (best is None or (len(found), sum(len(m[0]) for m in found)) > best[0]):
            best = (len(found), sum(len(m[0]) for m in found)), card
    return best[1] if best else None


@functools.lru_cache(maxsize=1)
def _told_askings() -> tuple[tuple[frozenset[str], int], ...]:
    held, _ = _askings()
    return tuple((stems, at) for at, card in enumerate(held) for ask in card["ask"] if len(stems := _told_stems(ask) - {_stem(w) for w in ASKING}) > 1)


def told(question: str) -> dict | None:
    """The card with an asking whose every telling word is in a longer question and which covers most of what that says."""
    held, askings = _askings()
    said = _told_stems(question) - {_stem(w) for w in ASKING}
    whole = sum(askings.weight(w) for w in said)
    fits: dict[int, float] = {}
    for stems, at in _told_askings():
        if stems <= said and (size := sum(askings.weight(w) for w in stems)) > fits.get(at, 0):
            fits[at] = size
    if not fits or max(fits.values()) < _COVERS * whole:
        return None
    best = max(fits.values())
    top = [at for at, size in fits.items() if size == best]
    return held[top[0]] if len(top) == 1 else None
