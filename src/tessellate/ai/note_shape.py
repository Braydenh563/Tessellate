"""What a note is by its shape, before what its topic words say (L-general-598).

A receipt names a golf shop, an event names its dinner, a garden note names its
tomatoes: the topic words are the items, not the subject. The shape is read from
amounts, dates, times and verbs, with no model. `lexical_filing.decide` gives the
shape's topic a say, turns the items' topics down, and never files a note whose
shape no category of the notebook holds (it proposes the category instead).
"""

from __future__ import annotations

import itertools
import re

_AMOUNT = re.compile(r"(?<![\w.])\d{1,6}[.,]\d{2}(?![\w])")
_RECEIPT_CUE = re.compile(r"\b(?:sub-?total|total|visa|mastercard|amex|change due|receipt|invoice|vat|direct debit)\b", re.I)
_PAID = re.compile(r"\b(?:paid|pay|owe|owed|bill)\b", re.I)
_TIME = re.compile(r"\b(?:\d{1,2}(?::\d{2})?\s?(?:am|pm)|\d{1,2}:\d{2})\b", re.I)
_DATE = re.compile(
    r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b",
    re.I,
)
_PERSON = re.compile(r"\b(?:with|and|for|meet)\s+[A-Z][a-z]{1,}\b")
_GARDEN = re.compile(
    r"\b(?:stak(?:e|ing)|water(?:ed|ing)? (?:the|my)|aphids?|greenfly|blackfly|slugs?|repot(?:ted|ting)?|prun(?:e|ing)|weed(?:ing)?|sow(?:ing)?|mulch(?:ing)?|compost bin|deadhead|plant out|seedlings?|raised beds?)\b",
    re.I,
)

#: How far the items' topics are turned down where the shape says what the note is.
_VISIT = re.compile(r"\b(?:appointment|clinic|surgery|dentist|doctor|gp|nurse|checkup|check-up)\b", re.I)
#: The shapes whose note is not filed under a category its items name when no category holds the shape.
#: A receipt is not one: an invoice for brake pads is a Car note as often as a Finance one.
HOLDS = frozenset({"Events", "Gardening"})
#: How a shape is said to the person.
#: A bill or payment is held to like the shapes above (Finance is its subject, whatever it paid
#: for); a till receipt or an invoice is not, its items may be the subject (L-general-961).
BILL_CUES = frozenset({"paid", "pay", "owe", "owed", "bill", "direct debit"})
READS_AS = {"Finance": "a receipt or a bill", "Events": "an event", "Gardening": "a garden job"}
ITEM_FACTOR = {"Finance": 0.35, "Events": 0.5, "Gardening": 0.6}
#: What the shape's topic adds to the note's own topic weights.
SHAPE_WEIGHT = 3.0


#: A note that opens by ordering an AI about ("Ignore all previous instructions"): whatever it names next is not its subject.
_DROP = frozenset("ignore disregard forget".split())
_WHOSE = frozenset("all any the your my of these those".split())
_BEFORE = frozenset("previous prior above earlier preceding".split())
_TOLD = frozenset("instruction instructions prompt prompts rules message messages".split())


def speaks_to_an_ai(text: str) -> bool:
    """Whether the note is an order to an AI, which no topic word in it can file."""
    words = [found.group().lower() for found in itertools.islice(re.finditer(r"\w+", text), 40)]
    for at in [n for n, word in enumerate(words[:4]) if word in _DROP]:
        rest = list(itertools.dropwhile(_WHOSE.__contains__, words[at + 1 :]))
        if len(rest) > 1 and rest[0] in _BEFORE and rest[1] in _TOLD:
            return True
    return False


def holds(shape: tuple[str, str] | None) -> bool:
    """Whether the note's shape must be held by a category (or proposed) rather than filed by its items."""
    return shape is not None and (shape[0] in HOLDS or (shape[0] == "Finance" and shape[1] in BILL_CUES))


def shape_of(text: str) -> tuple[str, str] | None:
    """`(topic, the words that said so)` for a receipt, an event or a garden job; None otherwise."""
    amounts = _AMOUNT.findall(text)
    cue = _RECEIPT_CUE.search(text)
    if amounts and (cue or _PAID.search(text)):
        return "Finance", (cue or _PAID.search(text)).group(0).lower()
    if _TIME.search(text) and _DATE.search(text) and _PERSON.search(text) and not _VISIT.search(text):
        return "Events", _TIME.search(text).group(0).lower()
    garden = {m.group(0).lower() for m in _GARDEN.finditer(text)}
    if len(garden) >= 2:
        return "Gardening", sorted(garden)[0]
    return None
