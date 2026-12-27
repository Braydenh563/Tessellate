"""What a mistyped line was meant to say, read as a whole (L-chat-3247).

`spelling.fix` reads one word at a time by its letters. That leaves three kinds of slip it cannot see: a word
whose letters are near several others ("ho" is "how" before "many" and "to" before "the"), two words run together
where neither is small ("ownsthe", "thewifi"), and a real word typed for another ("last weak", "make a not").
What settles each is the words around it, so this module chooses the reading of the line that is likeliest as a
whole: every word may stand as typed, be a word one slip away, or be two words with the space missed, and each
reading is scored by how likely the slip is and how often its words are written side by side.

Side by side comes from three places, the notebook's own first: the pairs its notes write (`typo_context.CTX`), the
app's help and acts, and everyday English (`data/word_pairs.json`, built by `scripts/build_word_pairs.py`).

It is slow to change what is a word. A name, a word the notebook holds, a figure, code and anything in capitals
stand; a real word is changed only when nobody writes it beside its neighbours and the word one slip away is
written there often. Nothing is decided by a list of misspellings.
"""

from __future__ import annotations

import math
import os.path
import re
from functools import lru_cache
from types import MappingProxyType
from typing import NamedTuple

from tessellate.ai.key_distance import _sub_cost
from tessellate.ai import own_words, spelling, typo_context, variants
from tessellate.core.calendar_words import MONTHS_LOWER, WEEKDAYS_LOWER
from tessellate.data import table
from tessellate.core.lazyre import lazy_compile

_PUNCTUATION = "?!.,:;"
_LEVELS = {c: n / 2 for n, c in enumerate("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOP")}
_START, _END, _FIGURE = "<s>", "</s>", "<num>"
#: The costs, in natural-log units: how rarely each slip happens to a word, from the owner's banked typos
#: (`tests/fixtures/owner_typos.json`: of 862 words 41 have two letters swapped, 35 one left out, 31 one too many, 20
#: the next key), shared between the places and the letters it could have happened to.
_SWAP, _DOUBLED, _DROPPED, _EXTRA, _NEXT_KEY, _SOUND, _OTHER = 4.4, 4.6, 4.9, 8.0, 6.6, 6.2, 9.5
#: One letter typed twice, which this owner does about as often as leaving one out.
_TWICE = 5.0
#: And more for a letter that no key beside it explains, most of all inside the word.
_STRAY, _STRAY_INSIDE = 2.0, 5.0
_RUN_ON, _TWO_SLIPS = 4.5, 9.0
#: The first letter is seldom the wrong one, and least of all another key.
_FIRST, _FIRST_KEY = 2.0, 3.5
#: What it costs to say a word that is a word was a slip, on top of the slip; and one the notebook or the app writes.
_REAL, _HELD = 0.5, 2.5
#: How much of what the other word gains by being common is taken off again: most for a long word, which a slip seldom
#: makes out of another, and for one hardly anybody writes ("cowl", "fete"), which nobody writes by chance.
_SHARE, _SHARE_RARE = 0.4, 1.0
#: And more when it changes the first letter: "do" is not "to", "save" is not "have".
_REAL_FIRST = 1.5
#: What it costs to leave a word that is none as it is, and each letter of it: a long run of letters is not two
#: words by chance. A word only a word list has ("ad", "lates") is between the two.
_UNREAD, _A_LETTER, _HARDLY = 7.0, 1.0, 4.0
#: How far ahead a reading must be of the next one to be taken without offering the other; how far for a word of one,
#: two or three letters that is not two of them swapped, which is near many words; and what is a tie.
_ALONE, _SURE, _TIE = 4.0, (0.0, 2.5, 2.5, 1.5), 2.0
#: How much smaller a slip has to be to settle a tie.
_SMALLER = 1.5
#: The same for a word that is a word: it stands unless the other reading is ahead of it.
_AHEAD = 0.6
#: A word this common is anybody's: that a note uses it does not make it the notebook's own.
_ANYBODYS, _EVERYWHERE = 500.0, 40_000.0
_OWN_COUNT, _TITLE_COUNT = 200.0, 2000.0
#: A pair missing from the table was written fewer times than this.
_UNSEEN, _RARE_FROM = 16.0, 40.0
#: Words written before a plural and after one, and what a noun that is not one costs there ("how many documenta",
#: "which modesl are").
_MANY = frozenset(("many", "few", "these", "those", "several", "both"))
_OF_MANY = frozenset(("are", "were"))
_ONE_OF_MANY = 3.5
_LONGEST = 30
_SMALL_HALVES = frozenset(("a", "i"))
#: A line longer than this is a passage, not a question typed in a hurry: its words are read one at a time.
MAX_WORDS = 40
#: What the chip under a repaired line's answer sends, and a person can type.
AS_TYPED = "As typed: "
_AS_TYPED = re.compile(r"^\s*as typed\s*:\s*", re.I)


def as_typed(text: str) -> str | None:
    """The words after "As typed:", which are read letter by letter, or None."""
    marked = _AS_TYPED.match(text)
    return text[marked.end():] or text if marked else None


class Change(NamedTuple):
    """The word at `at`, as typed, what it was read as, and the other reading when the two were close."""

    at: int
    typed: str
    read: str
    other: str | None


@lru_cache(maxsize=4096)
def _after(word: str) -> dict[str, float]:
    """How often each word is written straight after `word` ("" for how often it is written at all)."""
    row = table("word_pairs.json")["after"].get(word, "")
    return {w: 2.0 ** _LEVELS[group[0]] for group in row.split(";") if group for w in group[2:].split(" ")}


@lru_cache(maxsize=1)
def _total() -> float:
    return sum(_after("").values())


class _Notebook(NamedTuple):
    """The words that are the person's own, for one line."""

    words: frozenset
    titles: dict
    pairs: frozenset

    def holds(self, word: str) -> bool:
        return word in self.words or word in self.titles

    def count(self, word: str) -> float:
        if self.titles.get(word, 0.0) >= 1.0:
            return _TITLE_COUNT
        return _OWN_COUNT if self.holds(word) else 0.0


_NOBODYS = _Notebook(frozenset(), {}, frozenset())


def _notebook(known) -> _Notebook:  # noqa: ANN001
    ctx = typo_context.CTX.get()
    held = own_words.current()
    words = known if isinstance(known, frozenset) else frozenset(known)
    return _Notebook(words | held if held else words, ctx.own if ctx else {}, ctx.pairs if ctx else frozenset())


def _standing(word: str, book: _Notebook) -> float | None:
    """What it costs to leave `word` as typed: None when nothing else is meant (a name, a unit, the notebook's own
    word), 0 for a word people write, more for one only a list has, most for none."""
    common = _after("").get(word, 0.0)
    if word in _names() or (common < _ANYBODYS and book.holds(word)):
        return None
    if common or book.holds(word):
        return 0.0
    if (len(word) > 3 or word in spelling._SHORT) and word in spelling._recognised():
        return _UNREAD if _run_together(word) else 0.0
    listed = word in spelling.short_english() or word in spelling.KNOWN_SHORT or spelling.is_word(word)
    return _HARDLY if listed else _UNREAD + _A_LETTER * len(word)


def one_slip(typed: str, read: str) -> bool:
    """Whether `read` is `typed` with one slip put right."""
    return any(made == read for made, _ in _one_slip(typed))


def written(word: str) -> bool:
    """Whether people write `word` at all."""
    return word in _after("")


@lru_cache(maxsize=1024)
def _run_together(word: str) -> bool:
    """A command of the app's that is two words anywhere else ("thisweek")."""
    return any(_after("").get(word[:i], 0.0) > _EVERYWHERE and _after(word[:i]).get(word[i:], 0.0) > _ANYBODYS for i in range(2, len(word) - 2))


def _count(word: str, book: _Notebook) -> float:
    if word == _END:
        return _after("")[_START]
    return _after("").get(word, 0.0) + book.count(word) + 0.5


@lru_cache(maxsize=4096)
def _unlisted(word: str) -> float:
    """The share of what is written after `word` that the table's row leaves out."""
    count = _after("").get(word, 0.0)
    return 1.0 if not count else min(1.0, max(0.05, 1.0 - sum(_after(word).values()) / count))


def _likely(before: str, word: str, book: _Notebook) -> float:
    """The log chance of `word` straight after `before`: worked out once for two words the notebook has nothing to say of."""
    if book.holds(before) or book.holds(word) or (before, word) in book.pairs:
        return _chance(before, word, book)
    return _anybodys(before, word)


@lru_cache(maxsize=65536)
def _anybodys(before: str, word: str) -> float:
    return _chance(before, word, _NOBODYS)


def _chance(before: str, word: str, book: _Notebook) -> float:
    every = _after("")
    count = every.get(before, 0.0) + book.count(before)
    beside = _after(before).get(word, 0.0) + (40.0 if (before, word) in book.pairs else 0.0)
    if beside:
        return math.log(beside / (count + 50.0))
    alone = _unlisted(before) * _count(word, book) / _total()
    expected = alone * (count + 50.0)
    #: Missing from the table though both words are common: hardly anybody writes it.
    if expected > _UNSEEN:
        alone = _UNSEEN / (1.0 + expected / _RARE_FROM) / (count + 50.0)
    one_of_many = (before in _MANY and not word.endswith("s")) or (word in _OF_MANY and not before.endswith("s") and before + "s" in every)
    return math.log(alone) - (_ONE_OF_MANY if one_of_many else 0.0)


def _gap(word: str, i: int) -> float:
    """What it costs to have left out, or added, the letter at `i` of `word`."""
    if i and word[i] == word[i - 1]:
        return _DOUBLED
    return _DROPPED + (_FIRST if i == 0 else 0.0) + (0.0 if word[i] in "aeiou'" else 0.3)


@lru_cache(maxsize=8192)
def _one_slip(word: str) -> tuple[tuple[str, float], ...]:
    """Every string one slip from `word`, with what that slip costs; most are no word. None for a run of letters longer
    than any word, whose slips would be as many as its letters and each as long."""
    if len(word) > _LONGEST:
        return ()
    out: dict[str, float] = {}

    def add(made: str, cost: float) -> None:
        if made and made != word and cost < out.get(made, 99.0):
            out[made] = cost

    n = len(word)
    for i in range(n):
        first = _FIRST_KEY if i == 0 else 0.0
        if i + 1 < n:
            add(word[:i] + word[i + 1] + word[i] + word[i + 2:], _SWAP)
        twice = i and word[i] == word[i - 1]
        #: A key hit with the one meant is beside it; any other letter is there because it was meant ("flaot", "flat").
        stray = 0.0 if any(_sub_cost(word[i], c) == 0.5 for c in word[max(0, i - 1):i] + word[i + 1:i + 2]) else _STRAY_INSIDE if 0 < i < n - 1 else _STRAY
        add(word[:i] + word[i + 1:], _TWICE if twice else _gap(word, i) + _EXTRA - _DROPPED + stray)
        for c in "abcdefghijklmnopqrstuvwxyz":
            if c != word[i]:
                add(word[:i] + c + word[i + 1:], {0.5: _NEXT_KEY, 0.6: _SOUND}.get(_sub_cost(word[i], c), _letter_for(word, i, c)) + first)
    for i in range(n + 1):
        for c in "abcdefghijklmnopqrstuvwxyz'":
            made = word[:i] + c + word[i:]
            add(made, _gap(made, i))
    return tuple(out.items())


def _letter_for(word: str, i: int, c: str) -> float:
    """What it costs to have written the letter at `i` for `c`: less for one vowel of two ("weak", "week")."""
    vowels = "aeiou"
    beside = word[max(0, i - 1):i] + word[i + 1:i + 2]
    return _SOUND if word[i] in vowels and c in vowels and any(v in vowels for v in beside) else _OTHER


def _of_the_app(word: str) -> bool:
    """A word the app's own help uses that is seldom written elsewhere ("ocr", "nodes")."""
    return _after("").get(word, 0.0) < _ANYBODYS and spelling._app_counts().get(word, 0) > 1


@lru_cache(maxsize=8192)
def _slip_words(word: str) -> frozenset:
    return frozenset((word, *(made for made, _ in _one_slip(word))))


def _anyone(word: str, book: _Notebook) -> bool:
    """Whether the notebook holds neither `word` nor anything one slip from it: what it may have been is then the same
    in every notebook."""
    near = _slip_words(word)
    return near.isdisjoint(book.words) and book.titles.keys().isdisjoint(near)


def _slips(word: str, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    """The words one slip from `word`."""
    every, listed = _after(""), spelling._recognised()
    return [((made,), cost) for made, cost in _one_slip(word) if made in every or (len(made) > 2 and (book.holds(made) or _of_the_app(made))) or (len(made) > 3 and made in listed)]


def _named(word: str, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    """The notebook's own words, the days and the months one slip from a word typed with a capital, which is a name:
    only by a slip past its first letter, and never one that is a name or a word as it stands. A letter for another that
    is not beside it is another name ("Bronwyn", "Marian"), not a slip."""
    if len(word) < 4 or word in _names() or not _standing(word, book):
        return []
    return _name_and(word, book) + [((made,), cost) for made, cost in _one_slip(word) if made[0] == word[0] and _hand_slip(word, made) and (made in _calendar() or (len(word) > 4 and book.holds(made)))]


def _hand_slip(word: str, made: str) -> bool:
    """Whether the fingers made `word` of `made`: a letter swapped, missed, doubled, or the key beside it."""
    odd = [(a, b) for a, b in zip(word, made, strict=False) if a != b]
    return len(word) != len(made) or len(odd) > 1 or _sub_cost(*odd[0]) == 0.5 or made in _calendar()


@lru_cache(maxsize=1)
def _calendar() -> frozenset:
    """The days and the months: the names that everybody's lines hold."""
    return frozenset((*WEEKDAYS_LOWER, *MONTHS_LOWER, "today", "tomorrow", "tonight", "yesterday"))


def _titled(word: str, before: str, after: str, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    """The slips of `word` that make two words of a title beside the word next to it: "my shopping lit"."""
    if (before, word) in book.pairs or (word, after) in book.pairs or len(word) < 3:
        return []
    one_or_many = (word + "s", word[:-1] if word[-1] == "s" else "")
    return [((made,), cost) for made, cost in _one_slip(word) if ((before, made) in book.pairs or (made, after) in book.pairs) and made not in one_or_many]


def _a_name(word: str, book: _Notebook) -> bool:
    return book.holds(word) or word in _names() or word in _calendar()


def _after_i(word: str, before: str) -> bool:
    """Whether `word` is one that follows "I": "Iwant", "did Iwrite"."""
    return len(word) > 1 and (word in _after("i") or (before in _ASKS and word in _after("")))


def _joined(core: str, before: str, book: _Notebook) -> tuple[str, str] | None:
    """The two words of one with a capital inside, when the space was missed: "doI", "Iwant", "theLisbon". Any
    other is a name or code ("iPhone", "camelCase")."""
    inside = re.search("[A-Z]", core[1:])
    at = inside.end() if inside else int(core[0] == "I")
    if not at:
        return None
    a, b = core[:at].lower(), core[at:].lower()
    if core[0] == "I" and at == 1:
        two = _after_i(b, before) and core.lower() not in _after("") and core.lower() not in _names()
    elif core[at:] == "I":
        two = len(a) > 1 and core[:at].islower()
    else:
        two = _after("").get(a, 0.0) > _EVERYWHERE and core[at + 1:].islower() and _a_name(b, book)
    return (a, b) if two else None


#: First names a lower-case line had respelt as another word ("greyson" as "greys on"): the 14 of 503 common ones (L-chat-3401).
_FIRST_NAMES = frozenset("amy axel brody callum colton easton gabriella greyson jace kinsley maeve norah tegan xander".split())


@lru_cache(maxsize=1)
def _names() -> frozenset:
    """Words nearly always written with a capital."""
    return frozenset(table("word_pairs.json")["names"].split(" ")) | _FIRST_NAMES


#: "St" before a saint's name: "take st john's wort" was read "takest", and "see st ives" "at ives".
_SAINT = lazy_compile(r"\bst\.? (?:(?:john|george|paul|peter|mary|james|andrew|patrick|alban|helen|david|nichola|thoma|joseph|michael|bernard|martin)s?|ives|louis|lucia|kitts|moritz|petersburg|pancras|austell|neots|tropez)\b", re.I)


def names_in(text: str) -> frozenset:
    """The names in `text`, which no reader respells: "theo" is not "the". Three small letters may be a slip ("lit")."""
    words = (token.strip("?!.,:;()'\"").removesuffix("'s") for token in text.split())
    return _names() & {_plain(w) for w in words if len(w) > 3 or w[:1].isupper() or w in _FIRST_NAMES} | ({"st"} if _SAINT.search(text) else set())


def _halves(word: str, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    """`word` as two words with the space missed."""
    every, listed = _after(""), spelling._recognised()
    if word in _names():
        return []

    def good(part: str) -> bool:
        return part in _SMALL_HALVES or (len(part) > 1 and part in every) or (len(part) > 2 and (book.holds(part) or part in listed))

    def runs(a: str, b: str) -> bool:
        """Something says they are two: "tailscale" and "wishlist" are written as one. Of "a" and "i", which any word
        may start or end with ("dashi"), only that the two are written together does."""
        return (b in _after(a)) if min(len(a), len(b)) == 1 else any(every.get(w, 0.0) > _EVERYWHERE or w in _calendar() for w in (a, b)) or b in _after(a) or (a, b) in book.pairs or (book.holds(a) and book.holds(b))

    #: "aand" is a letter doubled, not "a and".
    start = 2 if word[0] == word[1] else 1
    return [((a, b), _RUN_ON) for a, b in ((word[:i], word[i:]) for i in range(start, len(word))) if good(a) and good(b) and runs(a, b) and (b not in ("on", "or") or a in every or book.holds(a))]


def _name_and(word: str, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    """A name of the notebook's run into the small word after it ("Priyaat 5pm")."""
    cuts = ((word[:i], word[i:]) for i in range(3, len(word) - 1))
    return [((a, b), _RUN_ON) for a, b in cuts if ((book.holds(a) and _after("").get(a, 0.0) < _ANYBODYS) or a in _calendar()) and (_after("").get(b, 0.0) > _EVERYWHERE or b in _calendar())]


def _readings(word: str, book: _Notebook, before: str, after: str, few: bool) -> list[tuple[tuple[str, ...], float]]:
    """What a typed word may have been, with what each costs; as typed comes first. In a line of a `few`
    words nothing around a word that is one says it was a slip ("hat stand")."""
    stands = _standing(word, book)
    #: After a figure a short run of letters is a unit ("500 g in oz", "3 pm"). A word with cues of
    #: its own ("form", "from") is `typo_context`'s to read.
    if stands is None or len(word) < 2 or word in typo_context.CONFUSIONS or (before == _FIGURE and len(word) < 4 and word not in _after(_FIGURE)):
        return [((word,), 0.0)]
    if stands > _HARDLY:
        return _of_no_word(word, stands, book, before, after)
    if _fits(word, stands, book, before, after, few):
        return [((word,), 0.0)]
    return [((word,), 0.0), *_real_slips(word, stands, book)]


def _of_no_word(word: str, stands: float, book: _Notebook, before: str, after: str) -> list[tuple[tuple[str, ...], float]]:
    """The readings of letters that are no word."""
    if spelling._y_to_i(word) or spelling._fixed_phrase(word, after):
        return [((word,), 0.0)]  # a rule of the speller's own reads it
    found = _slips(word, book) + (_halves(word, book) if len(word) > 2 else [])
    if not found and len(word) > 5 and (read := spelling.fix(word, before=before, after=after, known=book.words)):
        found = [(tuple(read[0].split(" ")), _TWO_SLIPS)]
    return [((word,), stands), *found]


def _fits(word: str, stands: float, book: _Notebook, before: str, after: str, few: bool) -> bool:
    """Whether a word that is one is left alone: "cor" for "ocr", a short form no sentence has, is the speller's to read."""
    if stands and any(cost == _SWAP and made in spelling.KNOWN_SHORT for made, cost in _one_slip(word)):
        return True
    if word in _HAND_VERBS and before in _DOERS and after in _DONE_TO:
        return True
    return (few and not stands) or (_likely_beside(before, word, book) and _likely_beside(word, after, book))


#: Things done with the hands that are written far less than the word one key away ("sew" was read as "see", "wax a
#: car" as "was"): left alone where a doer comes before and a thing after, which is where only a verb goes.
_HAND_VERBS = frozenset(("sew", "sow", "wax", "darn", "bud"))
_DOERS = frozenset(("to", "i", "you", "me", "we"))
_DONE_TO = frozenset(("a", "an", "the", "my", "some", "up", "on"))


def _real_slips(word: str, stands: float, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    """The words a word that is one may be a slip of."""
    return list(_anyones_slips(word, stands)) if _anyone(word, book) else _slips_of_a_word(word, stands, book)


@lru_cache(maxsize=8192)
def _anyones_slips(word: str, stands: float) -> tuple:
    return tuple(_slips_of_a_word(word, stands, _NOBODYS))


def _slips_of_a_word(word: str, stands: float, book: _Notebook) -> list[tuple[tuple[str, ...], float]]:
    #: A word that is a word is not a slip for being rarer than another ("router", "route"): only for standing where
    #: it is never written, so what the other gains by being common is taken off again, or most of it.
    extra = _HELD if book.holds(word) or _of_the_app(word) else 0.0 if stands else _REAL
    share = _SHARE if stands or (len(word) < 5 and word in _after("")) else _SHARE_RARE
    mine = math.log(_count(word, book))
    return [
        (r, c + extra + (0.0 if r[0][0] == word[0] else _REAL_FIRST) + share * max(0.0, math.log(_count(r[0], book)) - mine))
        for r, c in _slips(word, book) if not _akin(word, r[0])
    ]


_ENDINGS = frozenset(("", "s", "'s", "d", "ed", "r", "er", "es", "y", "ly", "n", "en"))


def _akin(a: str, b: str) -> bool:
    """Two forms of one word ("store", "stored"; "harbour", "harbor"): the one typed was meant."""
    if variants.canonical(a) == variants.canonical(b):
        return True
    stem = len(os.path.commonprefix((a, b)))
    return stem > 2 and all(w[stem:] in _ENDINGS for w in (a, b))


def _likely_beside(a: str, b: str, book: _Notebook) -> bool:
    """Whether `b` is written after `a` about as often as anywhere: "a not" is a pair, though hardly ever meant."""
    if (a, b) in book.pairs:
        return True
    beside = _after(a).get(b, 0.0)
    return beside * _total() * 2.0 >= _after("").get(a, 0.0) * _after("").get(b, 0.0) > 0.0


def _plain(token: str) -> str:
    return "<num>" if token[:1].isdigit() else token.lower().replace("’", "'")


def _as_it_is(core: str) -> bool:
    """A figure, code and capitals are what they are."""
    return not core.isalpha() or (len(core) > 1 and core.isupper())


def _beside(tokens: list[str], cores: list[str], plain: list[str]) -> list[tuple[str, str]]:
    """The words before and after each; a stop between two ("mum, bread") leaves neither beside the other."""
    joined = [t == c for t, c in zip(tokens, cores, strict=True)]
    befores = [_START, *(w if on else _START for w, on in zip(plain, joined, strict=True))]
    afters = [*(w if on else _END for w, on in zip(plain[1:], joined, strict=False)), _END]
    return list(zip(befores, afters, strict=False))


def _the_other_side(before: list[str]) -> bool:
    """Whether the next word is what something is compared to: it answers the first side ("walked compared to ran"),
    not the word beside it, so "to ran" says nothing against it."""
    return before[-2:] == ["compared", "to"] or before[-1:] in (["vs"], ["versus"])


def _left_alone(plain: list[str], book: _Notebook, slang) -> list[bool]:
    """The words the caller spells out itself, and the "the" of "the to do list", which is never "them to do"."""
    return [w in slang and not book.holds(w) or plain[i : i + 3] == ["the", "to", "do"] for i, w in enumerate(plain)]


def _ways(tokens: list[str], cores: list[str], book: _Notebook, slang) -> list[list[tuple[tuple[str, ...], float]]]:
    """For each token, its readings: one only for what must stand."""
    plain = [_plain(c) for c in cores]
    said = _left_alone(plain, book, slang)
    #: A word the caller spells out itself ("pls", "wehn") is left to it, and read here as what it stands for.
    plain = [slang[w] if s and " " not in slang.get(w, " ") else w for w, s in zip(plain, said, strict=True)]
    out = []
    for i, (core, beside) in enumerate(zip(cores, _beside(tokens, cores, plain), strict=True)):
        found = [((plain[i],), 0.0)]
        if not said[i] and not _as_it_is(core):
            found = _of_letters(core, plain[i], beside, book, i > 0, len(cores) < 3 or _the_other_side(plain[:i]))
        if len(found) == 1 and core.islower() and core.isalpha() and not book.holds(core):
            found = [((core,), 0.0), *_titled(core, *beside, book)]
        out.append(found)
    return out


def _of_letters(core: str, word: str, beside: tuple[str, str], book: _Notebook, inside: bool, few: bool) -> list[tuple[tuple[str, ...], float]]:
    """The readings of `core`, by how it is cased: two words run together at a capital, a name, or a word."""
    before, after = beside
    #: Typed twice, it was meant once: "the the" is not "them the".
    if word in beside:
        return [((word,), 0.0)]
    if two := _joined(core, before, book):
        return [((word,), _UNREAD), (two, 0.0)]
    if len(core) > 1 and not core[1:].islower():
        return [((word,), 0.0)]
    if inside and core[0].isupper():
        named = _named(word, book)
        return [((word,), _UNREAD + len(core) if named else 0.0), *named]
    found = _readings(word, book, before, after, few)
    #: "Cristopher called": a name nobody lists is not respelt as one a list has, only as one the notebook has.
    return found if core.islower() else [r for r in found if r is found[0] or r[0][0] in _after("") or book.holds(r[0][0])]


def read(tokens: list[str], known=frozenset(), slang=MappingProxyType({})) -> list[Change]:  # noqa: ANN001
    """The words of `tokens` (a line cut at its spaces) that were slips, and what each was. `slang` are the words the
    caller spells out itself, each with what it stands for."""
    if not 0 < len(tokens) <= MAX_WORDS:
        return []
    book = _notebook(known)
    cores = [t.rstrip(_PUNCTUATION) for t in tokens]
    ways = _ways(tokens, cores, book, slang)
    if all(len(w) == 1 for w in ways):
        return []
    ends = [t != c or i + 1 == len(cores) for i, (t, c) in enumerate(zip(tokens, cores, strict=True))]
    _asked_of_a_thing(cores, ways)
    _asked_what_it_is(cores, ways)
    return _changes(cores, ends, ways, book)


_VOWEL = frozenset("aeiouy")
_ASKS = frozenset(("do", "can", "could", "should", "would", "did"))
_A_THING = frozenset(("a", "an", "the", "my", "this", "that", "these", "those", "your", "all", "it", "them"))


#: A line that only asks what a word is: "what is a loin", "define statin", "what does manger mean".
_WHAT_IS = re.compile(r"(?:(?:so|ok|okay|and|hey) )?(?:what(?:'?s| is| are) (?:a |an )?|define |(?:the )?(?:meaning|definition) of |what does (?:a |an )?)([a-z]+)(?: mean)?")


def _asked_what_it_is(cores: list[str], ways: list) -> None:
    """A real word asked about by itself is the word asked about, however near another it stands: a loin is no lion."""
    asked = _WHAT_IS.fullmatch(" ".join(cores).lower().replace("’", "'"))
    if asked and asked[1] in variants.english():
        i = max(n for n, core in enumerate(cores) if core.lower() == asked[1])
        ways[i] = ways[i][:1]


def _asked_of_a_thing(cores: list[str], ways: list) -> None:
    """"Who do I change the theme" has its thing already, so it asks how: the swap costs what it costs a word that
    is none. "Who do I call" and "who do I send the card to" ask for a person."""
    said = [c.lower() for c in cores]
    for i in range(len(said) - 4):
        asked = said[i] == "who" and said[i + 1] in _ASKS and said[i + 2] in ("i", "you", "we") and said[i + 4] in _A_THING
        if asked and said[-1] not in ("to", "for", "with", "from", "about", "by"):
            ways[i] = [(("who",), _UNREAD), (("how",), _SWAP)]


def _best(cores: list[str], ends: list[bool], ways: list, book: _Notebook) -> tuple[float, tuple]:
    """The likeliest reading of the line and its score (Viterbi over the words' readings, each word against the one
    before)."""
    held: dict[str, tuple[float, tuple]] = {_START: (0.0, ())}
    for i, readings in enumerate(ways):
        now: dict[str, tuple[float, tuple]] = {}
        for n, (words, cost) in enumerate(readings):
            inner = sum(_likely(a, b, book) for a, b in zip(words, words[1:], strict=False)) - cost
            close = _likely(words[-1], _END, book) if ends[i] else 0.0
            key = _START if ends[i] else words[-1]
            for last, (score, path) in held.items():
                total = score + _likely(last, words[0], book) + inner + close
                if key not in now or total > now[key][0]:
                    now[key] = (total, (*path, n))
        held = now
    return max(held.values(), key=lambda v: v[0])


def _in_company(i: int, cores: list[str], ways: list, book: _Notebook) -> bool:
    """Whether the line has another word to read this one by. Letters with no vowel that are no word say nothing
    ("qzxv wplk")."""
    others = ((core, found) for j, (core, found) in enumerate(zip(cores, ways, strict=True)) if j != i)
    return any(len(found) > 1 or not core.isalpha() or not _VOWEL.isdisjoint(core.lower()) or (_standing(core.lower(), book) or 0.0) <= _HARDLY for core, found in others)


def _plain_alone(read: tuple[str, ...], cost: float, book: _Notebook) -> bool:
    """A word alone has no line to be read by: two letters swapped or one of a double missed ("helo") is plain, and so
    are two words that stand together in a title of the notebook's ("carservice")."""
    return read in book.pairs if len(read) > 1 else cost <= _DOUBLED


def _changes(cores: list[str], ends: list[bool], ways: list, book: _Notebook) -> list[Change]:
    _, best = _best(cores, ends, ways, book)
    out = []
    for i, n in enumerate(best):
        if n and (_in_company(i, cores, ways, book) or _plain_alone(*ways[i][n], book)) and (read := _settled(i, cores, ends, ways, book)):
            taken, other = (_as_cased(cores[i], ways[i][k][0]) if k else None for k in read)
            out.append(Change(i, cores[i], taken, other))
    return out


def _in_turn(i: int, cores: list[str], ends: list[bool], ways: list, book: _Notebook) -> list[tuple[float, int]]:
    """The word's readings with the line's score for each, the best first, as far as one stands alone."""
    left, found = list(ways[i]), []
    while len(found) < 4:
        score, path = _best(cores, ends, [*ways[:i], left, *ways[i + 1:]], book)
        if found and found[0][0] - score >= _ALONE:
            break
        found.append((score, path[i]))
        left[path[i]] = (left[path[i]][0], 99.0)
    return found


def _settled(i: int, cores: list[str], ends: list[bool], ways: list, book: _Notebook) -> tuple[int, int] | None:
    """Which reading of the word at `i` is taken, and the next one when it is close (0 for none); None when the word
    is left as typed. The line is read again without each reading found: what it says then is the next."""
    found = _in_turn(i, cores, ends, ways, book)
    top, best = found[0]
    #: Several about as good: the one plainly the smaller slip, or else the speller's rules for a tie.
    good = [n for score, n in found if n and top - score < _TIE]
    taken = min(good, key=lambda n: ways[i][n][1])
    tied = len(good) > 1 and len(ways[i][best][0]) == 1
    if ways[i][taken][1] > _SWAP and not _met(i, ways[i][taken][0], ways, book):
        return None
    if tied and (len(cores[i]) < 3 or (taken != best and ways[i][best][1] - ways[i][taken][1] < _SMALLER)):
        return None
    score, second = next(((score, n) for score, n in found if n != taken), (top - _ALONE, 0))
    return (taken, second) if top - score >= _needed(cores[i], ways[i], taken, second) else None


def _met(i: int, words: tuple[str, ...], ways: list, book: _Notebook) -> bool:
    """Whether what a word is read as is ever written beside a word next to it, as typed or as read. A word nobody
    lists that only looks like another ("git rebase", "mirin") is left as typed, unless two letters are swapped."""
    before = [r[-1] for r, _ in ways[i - 1]] if i else [_START]
    after = [r[0] for r, _ in ways[i + 1]] if i + 1 < len(ways) else [_END]
    pairs = [*((b, words[0]) for b in before), *((words[-1], a) for a in after)]
    return len(words) > 1 or book.holds(words[0]) or any(b in _after(a) or (a, b) in book.pairs for a, b in pairs)


def _needed(typed: str, readings: list, taken: int, second: int) -> float:
    """How far ahead of the `second` reading the one taken has to be: a word stands unless another is ahead of it,
    and a very short one that is not two letters swapped is near many."""
    if not second:
        return _AHEAD
    return _SURE[len(typed)] if len(typed) < 4 and readings[taken][1] > _DOUBLED else 0.0


def _as_cased(typed: str, words: tuple[str, ...]) -> str:
    if len(words) == 2 and typed.lower() == "".join(words):
        at = len(words[0])  # each half as it was typed: "theLisbon" is "the Lisbon"
        return f"{typed[:at]} {typed[at:]}" if words[1] != "i" else f"{typed[:at]} I"
    said = " ".join("I" if w == "i" and len(words) > 1 else w for w in words)
    return said[0].upper() + said[1:] if typed[0].isupper() else said
