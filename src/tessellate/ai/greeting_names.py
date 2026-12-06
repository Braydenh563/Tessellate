"""Saved-name guards for the greeting (split from api/routes_insights.py, L624):
find a model's near-miss of the person's name, put the saved spelling back, and
refuse a greeting that addresses somebody else. Pure text; no model, no clock."""

from __future__ import annotations

import difflib
import re


#: How close a word has to be to the saved name before it is treated as the
#: model's attempt at it rather than as a different word. 0.72 accepts
#: "Braden"/"Brayden" (0.77) and "Sammy"/"Sam" (0.75) while refusing ordinary
#: words that merely share letters, "Sunday"/"Sam" scores 0.44.
NAME_SIMILARITY = 0.72


def _name_like_words(phrase: str) -> list[str]:
    """The capitalised words in a greeting that could be someone's name.

    The first word is skipped: every greeting starts with one ("Morning",
    "Welcome") and it is capitalised because it opens the sentence, not because
    it is a name.
    """
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", phrase)
    return [word for word in words[1:] if word[:1].isupper()]


def _name_mentions(phrase: str, name: str) -> list[str]:
    """Every word in the greeting that is the saved name or a near miss of it,
    the opening word included (unlike `_name_like_words`, which is about what
    *could* be a name; this is about what is an attempt at this one)."""
    target = name.lower()
    return [
        word
        for word in re.findall(r"[A-Za-z][A-Za-z'\-]*", phrase)
        if difflib.SequenceMatcher(None, word.lower(), target).ratio() >= NAME_SIMILARITY
    ]


def _repair_misspelt_name(phrase: str, name: str) -> tuple[str, bool]:
    """Put the saved spelling back where the model got it nearly right.

    Returns the phrase and whether anything was replaced. Only the *closest*
    candidate is replaced, and only one: a greeting with two near-miss names in
    it is not a spelling slip, it is a greeting for somebody else.
    """
    best: tuple[float, str] | None = None
    for word in _name_like_words(phrase):
        if word.lower() == name.lower():
            continue
        score = difflib.SequenceMatcher(None, word.lower(), name.lower()).ratio()
        if score >= NAME_SIMILARITY and (best is None or score > best[0]):
            best = (score, word)
    if best is None:
        return phrase, False
    return re.sub(rf"\b{re.escape(best[1])}\b", name, phrase, count=1), True


def _greets_a_stranger(phrase: str, name: str) -> bool:
    """True when the greeting addresses a name that is not the saved one.

    A vocative only: "Hello, Dave" and "Welcome back, Dave!" address someone,
    while "Time to write" and "Morning: Tuesday already" do not. Matching on
    the comma is what keeps ordinary capitalised words (a weekday, a place a
    persona mentions) from being read as names.
    """
    vocative = re.search(r",\s*([A-Z][A-Za-z'\-]*)\s*[.!?]?\s*$", phrase.strip())
    if not vocative:
        return False
    spoken = vocative.group(1)
    if not name:
        return True  # nobody to greet, so any name here is invented
    return spoken.lower() != name.lower()
