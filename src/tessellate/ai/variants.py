"""UK, Australian and US spellings read as one word (INBOX 895, the owner:
UK/AU and US spelling both handled).

"organise" and "organize", "colour" and "color", "centre" and "center",
"travelled" and "traveled" name the same thing. The pairs are not a list
typed here: they are found in the English list the documents editor already
ships (`frontend/vendor/wordlist/en.txt`, US and UK spellings both, read
through `spelling.english`), by the regular differences between the two
(-ise and -ize, -our and -or, -re and -er, a doubled l before an ending,
-ogue and -og, -ence and -ense, ae and oe), each kept only when both
spellings are in the list. A handful of words that follow no rule are named.

Search asks for both forms (`fts_group`), which is the index read both ways
without rebuilding it; the composer compares words by `canonical` (the US
form, arbitrarily, as the key), and answers keep the note's own spelling
because they are made from the note's text.
"""

from __future__ import annotations

from bisect import bisect_left
from contextvars import ContextVar
from functools import lru_cache

from tessellate.core.lazyre import lazy_compile

#: (UK pattern, US replacement), tried on the word's end or middle.
_RULES = (
    (lazy_compile(r"is(e|ed|es|ing|ation|ations|er|ers|able|ational)$"), r"iz\1"),
    (lazy_compile(r"ys(e|ed|es|ing|er|ers)$"), r"yz\1"),
    (lazy_compile(r"our(s|ed|ing|ite|ites|able|ful|less|ism|ist|er|ers)?$"), r"or\1"),
    (lazy_compile(r"([tb])re(s)?$"), r"\1er\2"),
    (lazy_compile(r"([tb])red$"), r"\1ered"),
    (lazy_compile(r"([tb])ring$"), r"\1ering"),
    (lazy_compile(r"ogue(s)?$"), r"og\1"),
    (lazy_compile(r"ence(s)?$"), r"ense\1"),
    (lazy_compile(r"ae(?=[a-z])"), "e"),
    (lazy_compile(r"oe(?=[a-z])"), "e"),
)
#: A doubled l before an ending ("travelled", "cancelling", "labelled"),
#: only when the stem with one l is the word ("fill" keeps "filled").
_DOUBLE_L = lazy_compile(r"^(.+[aeiou])ll(ed|ing|er|ers)$")
#: Pairs no rule makes.
NAMED = (
    ("grey", "gray"), ("greys", "grays"), ("programme", "program"), ("programmes", "programs"),
    ("aluminium", "aluminum"), ("jewellery", "jewelry"), ("plough", "plow"), ("moustache", "mustache"),
    ("pyjamas", "pajamas"), ("sceptical", "skeptical"), ("sceptic", "skeptic"), ("mould", "mold"),
    ("fulfil", "fulfill"), ("fulfils", "fulfills"), ("enrol", "enroll"), ("enrols", "enrolls"),
    ("skilful", "skillful"), ("judgement", "judgment"), ("ageing", "aging"), ("practise", "practice"),
    ("practised", "practiced"), ("practising", "practicing"), ("manoeuvre", "maneuver"),
    #: Not spellings but the same pairing: an irregular plural meets its
    #: singular in search ("find notes about knives" meets "Knife sharpening").
    ("knives", "knife"), ("shelves", "shelf"), ("loaves", "loaf"), ("wives", "wife"), ("leaves", "leaf"),
)
#: Two words a rule pairs that mean different things ("prise" a lid, a "prize").
_NOT_PAIRS = frozenset("prise prised prises prising".split())
#: Long enough that a rule cannot pair two unrelated short words ("tour" and "tor").
_MIN = 5


#: A cheap test per rule, so the regex runs on the few words it can change.
_GUARDS = (
    lambda w: "is" in w, lambda w: "ys" in w, lambda w: "our" in w, lambda w: w.endswith(("tre", "bre", "tres", "bres")),
    lambda w: w.endswith(("tred", "bred")), lambda w: w.endswith(("tring", "bring")), lambda w: "ogue" in w,
    lambda w: "ence" in w, lambda w: "ae" in w and len(w) >= 8, lambda w: "oe" in w and len(w) >= 8,
)


def _us_forms(word: str, words: frozenset) -> list[str]:
    out = []
    for (pattern, replacement), guard in zip(_RULES, _GUARDS):
        if not guard(word):
            continue
        candidate = pattern.sub(replacement, word, count=1)
        if candidate != word and candidate in words:
            out.append(candidate)
    double = _DOUBLE_L.match(word) if "ll" in word else None
    if double and double.group(1) + "l" in words and double.group(1) + "ll" not in words:
        candidate = double.group(1) + "l" + double.group(2)
        if candidate in words:
            out.append(candidate)
    return out


def _wordlist_path(name: str = "en.txt"):  # noqa: ANN202
    """`frontend/vendor/wordlist/en.txt`, the documents editor's English list
    (tier 60, US and UK spellings both; `docs/THIRD_PARTY.md`), or its
    four-letter part `en4.txt`, wherever the app is run from: the checkout, or
    a frozen bundle's root."""
    import sys
    from pathlib import Path

    roots = [Path(__file__).resolve().parents[3]]
    if getattr(sys, "frozen", False):
        roots.insert(0, Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)))
    for root in roots:
        path = root / "frontend" / "vendor" / "wordlist" / name
        if path.is_file():
            return path
    return None


@lru_cache(maxsize=1)
def _english_all() -> tuple[str, ...]:
    """The general English list (Brief 104, INBOX 895: "insanely" read as
    "in sanely", "expansive" as "expensive"): every alphabetic word of four
    letters or more, sorted. Shorter entries are left out on purpose: the list
    holds "nd", "ny" and "od" as abbreviations, which are the owner's slips for
    "and", "any" and "of". Empty when the list is missing (the speller then
    runs on its own lists, as before)."""
    #: Prefiltered and sorted by `wordlist/build.sh` (`en4.txt`), and kept a sorted tuple, not a set: search
    #: asks one word at a time (`is_english`, by bisection), and hashing 91k words was most of a cold load that
    #: CI ran at 67 ms against the 50 ms cap. The dialect lists build their set (`_english_set`) when first asked.
    path = _wordlist_path("en4.txt")
    if path is None:
        return ()
    with open(path, encoding="utf-8") as handle:
        return tuple(handle.read().split())


@lru_cache(maxsize=1)
def _english_set() -> frozenset:
    """`_english_all` as a set, for the spelling pairs and the dialect lists, which test words by the thousand."""
    return frozenset(_english_all())


def is_english(word: str) -> bool:
    """`word` (four letters or more) is in the shipped English list; a word of
    fewer letters, or with the list missing, is never claimed (VC8)."""
    words = _english_all()
    low = word.lower()
    at = bisect_left(words, low)
    return at < len(words) and words[at] == low


#: A UK spelling and its US one, by the rule that made the pair: (uk, us, rule). `rule` is the
#: index into `_RULES` ("ize" 0, "yze" 1, "our" 2, "re" 3 to 5, "ogue" 6, "ence" 7, "ae" 8 and 9),
#: "ll" for the doubled l, "named" for the pairs no rule makes.
_FAMILY_UK = frozenset({"uk", "au", "in"})
#: Canada keeps Britain's -our, -re, -yse, -ogue, -ence and doubled l, and America's -ize.
_CA_AMERICAN_RULES = frozenset({0})
#: The US forms Britain uses as well, so the UK list keeps them: "practice" is the British noun,
#: "program" a British computer program, "judgment" and "aging" are both used there.
_BOTH_COUNTRIES = frozenset("practice practiced practicing practices program programs judgment aging".split())
#: Pairs of two words that are not two spellings of one: a plural, which both countries write.
_PLURALS = frozenset({"knives", "shelves", "loaves", "wives", "leaves"})
_NAMED_AMERICAN_IN_CANADA = frozenset({"programme", "programmes", "aluminium"})


def _pair_for(word: str, words: frozenset):
    """The first rule (or the doubled l) that turns `word` into another word on the list, as (candidate, rule)."""
    for index, ((pattern, replacement), guard) in enumerate(zip(_RULES, _GUARDS)):
        if guard(word):
            candidate = pattern.sub(replacement, word, count=1)
            if candidate != word and candidate in words:
                return candidate, index
    double = _DOUBLE_L.match(word) if "ll" in word else None
    if double and double.group(1) + "l" in words and double.group(1) + "ll" not in words:
        candidate = double.group(1) + "l" + double.group(2)
        if candidate in words:
            return candidate, "ll"
    return None


@lru_cache(maxsize=1)
def _spelling_pairs() -> tuple[tuple[str, str, object], ...]:
    words = _english_set()
    out: list[tuple[str, str, object]] = []
    for word in sorted(words):
        if len(word) < _MIN or word in _NOT_PAIRS:
            continue
        if found := _pair_for(word, words):
            out.append((word, *found))
    out.extend((uk, us, "named") for uk, us in NAMED if uk not in _PLURALS)
    return tuple(out)


#: A document's language tag to the dialect list (the client's `docProse.variantOf`, same table).
_LANG_VARIANT = {"en-gb": "uk", "en-us": "us", "en-au": "au", "en-nz": "au", "en-ca": "ca", "en-in": "in"}


def variant_of_lang(tag: str) -> str | None:
    """The dialect a language tag names ("en-GB" is "uk"); "all" for a bare "en"; None for any
    other language, which no English list is read against (L-chat-259)."""
    low = str(tag or "").strip().replace("_", "-").lower()
    if low == "en":
        return "all"
    return _LANG_VARIANT.get(low)


@lru_cache(maxsize=8)
def english(variant: str = "all") -> frozenset:
    """The English list for one dialect (L-chat-236, D30): "us" without the British-only spellings,
    "uk" (and "au", "in") without the American-only ones, "ca" with Britain's -our, -re and doubled l
    and America's -ize, anything else ("all", "off", "auto") the whole list. The same stock either
    way: a word the two countries share is in both, and a US form Britain also writes
    ("practice", "program") stays in the British list."""
    words = _english_set()
    if variant == "us":
        return words - {uk for uk, _us, _rule in _spelling_pairs() if uk not in _BOTH_COUNTRIES}
    if variant in _FAMILY_UK:
        return words - {us for _uk, us, _rule in _spelling_pairs() if us not in _BOTH_COUNTRIES and us in words}
    if variant == "ca":
        drop = set()
        for uk, us, rule in _spelling_pairs():
            american = rule in _CA_AMERICAN_RULES or (rule == "named" and uk in _NAMED_AMERICAN_IN_CANADA)
            drop.add(uk if american else us)
        return words - (drop - _BOTH_COUNTRIES)
    return words


@lru_cache(maxsize=1)
def short_english() -> frozenset:
    """The three-letter words of the general list that are words ("oat",
    "gin", "yam", "fog": audit 1030 Z66), which a three-letter slip is never
    read away from. Left out of `english`, whose short entries include
    abbreviations; here a vowel is required, which drops those."""
    path = _wordlist_path()
    if path is None:
        return frozenset()
    with open(path, encoding="utf-8") as handle:
        return frozenset(w for w in (line.strip() for line in handle) if len(w) == 3 and w.isalpha() and w.isascii() and set(w) & set("aeiouy"))



@lru_cache(maxsize=1)
def pairs() -> dict[str, str]:
    """Every UK or Australian spelling the list holds, mapped to its US one."""
    words = english()
    table: dict[str, str] = {}
    for word in words:
        if len(word) < _MIN or word in _NOT_PAIRS:
            continue
        for us in _us_forms(word, words):
            table.setdefault(word, us)
    table.update(NAMED)
    return table


@lru_cache(maxsize=1)
def _others() -> dict[str, tuple[str, ...]]:
    grouped: dict[str, set[str]] = {}
    for uk, us in pairs().items():
        group = grouped.setdefault(us, {us})
        group.add(uk)
    out: dict[str, tuple[str, ...]] = {}
    for group in grouped.values():
        for word in group:
            out[word] = tuple(sorted(group - {word}))
    return out


def canonical(word: str) -> str:
    """The one spelling a word is compared by: its US form, else itself."""
    low = word.lower()
    return pairs().get(low, low)


def forms(word: str) -> tuple[str, ...]:
    """The word and its other spellings, the word first."""
    low = word.lower()
    return (low, *_others().get(low, ()))


#: Past forms no suffix rule folds. Only forms that are rarely
#: another word: not "saw", "left", "found", "felt".
IRREGULAR_PAST = {
    "ran": "run", "wrote": "write", "written": "write", "ate": "eat", "eaten": "eat", "swam": "swim", "swum": "swim",
    "rode": "ride", "ridden": "ride", "drove": "drive", "driven": "drive", "bought": "buy", "went": "go", "gone": "go",
    "flew": "fly", "flown": "fly", "took": "take", "taken": "take", "made": "make", "sold": "sell", "gave": "give",
    "given": "give", "came": "come", "told": "tell", "spoke": "speak", "spoken": "speak", "slept": "sleep", "paid": "pay",
    "met": "meet", "began": "begin", "begun": "begin", "broke": "break", "broken": "break", "chose": "choose",
    "chosen": "choose", "forgot": "forget", "forgotten": "forget", "sent": "send", "built": "build", "heard": "hear",
    "won": "win", "lost": "lose", "sat": "sit", "stood": "stand", "taught": "teach", "caught": "catch",
    "brought": "bring", "drank": "drink", "drunk": "drink", "sang": "sing", "sung": "sing", "wore": "wear", "worn": "wear",
    "woke": "wake", "grew": "grow", "grown": "grow", "fed": "feed",
}


#: "How have I been sleeping", "am I eating enough": the "-ing" word is what somebody does. In "the latest on running" it
#: is a subject, and the run notes are not every note that says "ran".
_STILL_GOING = lazy_compile(r"(?i)\b(?:been|(?:am|was|were|are) (?:i|we)|(?:i|we)(?:'m|'re| am| are| was| were)) (?P<v>[a-z]+ing)\b")
_DOUBLED = frozenset({"run", "swim", "win", "sit", "begin", "forget"})


def _still_going(lemma: str) -> str:
    """The "-ing" form of an irregular verb: "write" is "writing", "swim" is "swimming"."""
    if lemma in _DOUBLED:
        return f"{lemma}{lemma[-1]}ing"
    return f"{lemma.removesuffix('e')}ing"


@lru_cache(maxsize=1)
def _irregular_siblings() -> dict[str, tuple[str, ...]]:
    """Each irregular verb's other written forms: "run" is "ran", "ran" is "run"."""
    grouped: dict[str, set[str]] = {}
    for form, lemma in IRREGULAR_PAST.items():
        grouped.setdefault(lemma, {lemma}).add(form)
    out: dict[str, tuple[str, ...]] = {}
    for group in grouped.values():
        for word in group:
            out[word] = tuple(sorted(group - {word}))
    return out


def verbs_going(text: str) -> dict[str, tuple[str, ...]]:
    """The other written forms of each irregular verb a question says is still going: "been sleeping" is "sleep", "slept"."""
    said = {m["v"].lower() for m in _STILL_GOING.finditer(text.replace("\u2019", "'"))}
    return {_still_going(lemma): (lemma, *_irregular_siblings()[lemma]) for lemma in set(IRREGULAR_PAST.values()) if _still_going(lemma) in said}


#: For one search: other names of the people it says, by word ("genevieve": "gen"), and other forms of what they do
#: ("sleeping": "slept"). `search/name_terms.py` sets it.
NAMES: ContextVar[dict[str, tuple[str, ...]]] = ContextVar("other_names", default={})


def fts_group(term: str) -> str:
    """One FTS5 term as every spelling of it: "colour" is "(colour OR color)",
    "organise*" is "(organise* OR organize*)". A term with one
    spelling is returned as it came."""
    star = term.endswith("*")
    core = term[:-1] if star else term
    spelt = forms(core)
    #: An irregular form joins whole, never as a prefix: "ran*" would find "random".
    irregular = _irregular_siblings().get(core.lower(), ())
    named = [f'"{name}"' for name in NAMES.get().get(core.lower(), ())]
    #: The index splits "18,500" at its comma, so "18500" looks for both (L-general-3270).
    if core.isdigit() and len(core) > 3:
        named.append(f'"{int(core):,}"'.replace(",", " "))
    if len(spelt) == 1 and not irregular and not named:
        return term
    return "(" + " OR ".join([*(f"{w}*" if star else w for w in spelt), *irregular, *named]) + ")"


def lean(text: str) -> str:
    """pos, neg or neu: how clearly glad or upset `text` reads (`sentiment`, VADER),
    neu for anything not shaped like a remark (L-world-class-931).

    Here because the composer may not gain a new dependency (the boundary
    test, L-world-class-909) and this module is one it already reaches."""
    from tessellate.ai import sentiment

    return sentiment.remark_band(text, loose=True)
