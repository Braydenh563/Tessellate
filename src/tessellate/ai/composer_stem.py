"""The composer's stemmer: the key a word is matched on ("booked" meets "book", "josé" meets "jose").

`composer_ask` imports every name here,
so `composer_ask._stem` and `composer._stem` still work."""

from __future__ import annotations

import functools
import re
import unicodedata

from tessellate.ai import variants
from tessellate.core import text_memo

#: Words whose final "s" is not a plural: "news" is not "new", "lens" not
#: "len" (the stemmer's own rule, below; found by the 2026-10-10 triage).
_NOT_PLURAL = frozenset("atlas canvas news lens gas yes always perhaps series species means mathematics physics".split())


_VOWELS = "aeiou"


def _one_syllable_cvc(w: str) -> bool:
    """A stem of one vowel group ending consonant, vowel, consonant ("hir",
    "mak", "writ"): the shape that lost a silent "e" to its suffix (Porter's
    *o rule, held to one syllable so "open" never becomes "opene")."""
    if len(w) < 3 or w[-1] in _VOWELS + "wxy" or w[-2] not in _VOWELS or w[-3] in _VOWELS:
        return False
    groups = re.findall(r"[aeiou]+", w)
    return len(groups) == 1


@functools.lru_cache(maxsize=1 << 16)
def _unaccented(word: str) -> str:
    """"josé" as "jose": the key a word is matched on, so a name typed on a
    phone keyboard without its accents meets the note that has them (E14)."""
    if word.isascii():
        return word
    return "".join(c for c in unicodedata.normalize("NFKD", word) if not unicodedata.combining(c))


@text_memo.lru(1 << 15)
def _stem(word: str) -> str:
    """A light stem, so "testers" meets "tester" and "booked" meets "book".

    Suffixes only, and only on words long enough that taking one off leaves a
    word: a stemmer that turned "news" into "new" would match the wrong notes.
    A word without a suffix is left whole, so "same" is never "sam" (engine
    probe P1: "who is Sam" quoted "Same breakfast as the long runs"); the
    silent "e" a suffix took ("hiring", "making") is put back instead.
    """
    #: One key for the UK and US spellings ("colour" meets "color", INBOX
    #: 895); the answer is still made from the note's own words.
    return _stem_plain(variants.canonical(_unaccented(word.lower())))


#: Plurals whose singular ends in f or fe: "find notes about knives" must meet
#: "Knife sharpening" (grading round 1324).
_F_PLURALS = {"knives": "knife", "wives": "wife", "shelves": "shelf", "loaves": "loaf", "leaves": "leaf", "halves": "half", "calves": "calf"}


#: Past forms no suffix rule folds, so a question that says "run" meets the
#: note that says "Ran" (audit 1030 Z4: "when did I run 8 km" answered with
#: another run's sentence). Only forms that are rarely another word: not
#: "saw", "left", "found", "felt".
IRREGULAR_PAST = variants.IRREGULAR_PAST


def _stem_plain(word: str) -> str:
    """`_stem` without the spelling key: what the import-time tables use, so
    importing the composer never loads the English list."""
    w = word.lower()
    if w in _NOT_PLURAL:
        return w
    if w in IRREGULAR_PAST:
        return IRREGULAR_PAST[w]
    if w in _F_PLURALS:
        return _F_PLURALS[w]
    return _strip_suffix(w)


def _suffix_fits(w: str, suffix: str, least: int) -> bool:
    """`w` ends in `suffix` and keeps a stem of `least` letters (or is a
    "baked", "liked", "named": a three-letter stem that lost a silent "e";
    it ends in a consonant; "ahead" and "bread" do not qualify). An "x" is
    never doubled and takes no "e", so "fixed", "mixed" and "boxed" are "fix"."""
    short_ed = suffix == "ed" and len(w) == 5 and w[2] not in "aeiou" + "y" and w[-3] not in _VOWELS and (w[2] == "x" or _one_syllable_cvc(w[:-2]))
    return w.endswith(suffix) and (len(w) - len(suffix) >= least or short_ed)


def _after_suffix(w: str, suffix: str) -> str:
    """"running" is "run" and "stopped" is "stop": the doubled last
    consonant a suffix brought is taken off with it (INBOX 725, measured:
    "what do my notes say about running" missed every note that says "run"
    or is tagged it); "baked" gets its "e" back."""
    if suffix not in ("ing", "ed"):
        return w
    if len(w) >= 3 and w[-1] == w[-2] and w[-1] not in "aeioulsz":
        return w[:-1]
    return w + "e" if _one_syllable_cvc(w) else w


def _strip_suffix(w: str) -> str:
    for suffix, keep, least in (("ies", "y", 4), ("ied", "y", 2), ("ing", "", 3), ("ed", "", 4), ("es", "", 3), ("s", "", 3)):
        if not _suffix_fits(w, suffix, least):
            continue
        if suffix == "s" and w.endswith(("ss", "us", "is")):
            break
        if suffix == "es" and not w.endswith(("ches", "shes", "sses", "xes", "zes")):
            continue
        w = w[: len(w) - len(suffix)] + keep
        #: A plural of an "-ing" or "-ed" word folds like the word: "meetings"
        #: and "meeting" are one key (audit 1031 C8).
        if suffix in ("s", "es") and w.endswith(("ing", "ed")):
            return _strip_suffix(w)
        return _after_suffix(w, suffix)
    return w
