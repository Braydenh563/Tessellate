"""Word-level knowledge the digest's naming rules lean on: the shipped word list, calendar words, the verbs a to-do starts with (split out of composer_digest_sentences to keep it under its line cap).

Nothing here reads the per-turn context: these are pure lookups, so `composer_digest_sentences` and every later layer import them from here."""

from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path
from tessellate.core.calendar_words import MONTH_ALT
from tessellate.core.lazyre import lazy_compile


@lru_cache(maxsize=1)
def _dictionary() -> frozenset[str]:
    """The shipped English word list (the one spelling uses), read once; a
    word not in it ("Minecraft") is a name and keeps its capital."""
    root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) if getattr(sys, "frozen", False) \
        else Path(__file__).resolve().parents[3]
    try:
        return frozenset((root / "frontend/vendor/wordlist/en.txt").read_text(encoding="utf-8").split())
    except OSError:
        return frozenset()


_CALENDAR_WORD = lazy_compile(r"(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day|" + MONTH_ALT + r")\b")


#: Words that open a clause, never a title: "At Mia's barbecue" is lowered
#: though a name follows; "The Overstory" is not.
FUNCTION_WORDS = frozenset("""
at in on with for to from by of and but or so after before when while if then this that these those my your his her our
their it we they he she you a an as about into over under during since until because there here
""".split())


def _a_name(word: str, known: frozenset[str]) -> bool:
    """Whether a capitalised word the shipped list holds is a name all the
    same ("Lisbon", "Tokyo", "Sara"): the list is lower case, so a name
    and a word look alike in it; a word has its kin there ("glaze", "glazes",
    "glazed"), a name has none, and it is not one of the common words.
    Calendar words are names in English (hub, 2026-10-31: "proper-noun
    casing must survive the clause rewrite")."""
    from tessellate.ai import common_words

    if _CALENDAR_WORD.fullmatch(word.capitalize()):
        return True
    if word in common_words.WORDS or len(word) < 3:
        return False
    kin = {word + end for end in ("s", "es", "ed", "d", "ing", "er", "ers", "ly", "al", "y")}
    kin |= {word[: -len(end)] + add for end, add in (("s", ""), ("es", ""), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("y", "ies")) if word.endswith(end)}
    return not kin & known


#: The verbs a to-do or a piece of advice starts with. A list item that does
#: not start with one ("passport", "Tom to draft the spec", "pay cut") is a
#: thing, never put after "you still need to" (C3).
_LEAD_VERBS = frozenset("""
ask book buy call cancel change charge check clean collect compare confirm cook count decide do draft drop email
file fill find finish fix follow get give go invite keep learn listen look make meet message move order organise organize
pack pay phone pick plan post practise practice prepare print protect read register remember renew reply research
return review revise ring schedule sell send ship sign sort start stop study submit suggest take text tidy try update
use visit wash watch water write bring breathe arrange apply back focus feed hand note plant print prep put
set share slow smile stay walk wait sweep save see spend
""".split())
#: A verb that is also the first half of a noun ("pay cut", "book club",
#: "check list"): the item is the noun.
_NOUN_AFTER = frozenset("cut cuts rise raise slip day date list club form centre center room line rate card shop shelf store".split())


def _verb_led(text: str) -> bool:
    """Whether `text` starts with a verb, so a verb frame fits it."""
    words = re.findall(r"[A-Za-z][\w'-]*", text or "")
    if not words or words[0].lower() not in _LEAD_VERBS:
        return False
    # "Do not buy perfume again" is a rule to quote, and "Order 4471 from Amazon" names a thing: neither fits "you planned to" (R3-10).
    if len(words) >= 2 and words[0].lower() == "do" and words[1].lower() in ("not", "nt"):
        return False
    if re.match(r"\s*[A-Za-z][\w'-]*\s+#?\d{3,}\b", text or ""):
        return False
    return not (len(words) >= 2 and words[1].lower() in _NOUN_AFTER)


#: A step of a recipe or a manual is true on any day: "Simmer 25 minutes" is not a thing done "on 12 November" (audit 1222).
_STEP = lazy_compile(r"^\s*(?:then )?(?:simmer|bake|boil|roast|fry|grill|steam|poach|braise|chill|cool|cook|prove|proof|knead|soak|marinate|leave|let|cover|heat|preheat|stir|mix|rest|blend|toast)\b(?!ed|ing)", re.I)


def is_a_step(text: str) -> bool:
    """Whether the line tells how to do something, so the day it was written says nothing of it."""
    return bool(_STEP.match(text or "")) or _verb_led(text)


_WEEKDAY_ALONE = lazy_compile(r"^(?P<pre>on )?(?:(?:this|next|last) )?(?P<day>(?:mon|tues|wednes|thurs|fri|satur|sun)day)(?: (?P<part>morning|afternoon|evening|night))?(?P<at> (?:at .+|\d\S*(?: ?[ap]m)?))?$", re.I)


def weekday_alone(found):  # noqa: ANN001, ANN201
    """A weekday span said alone ("on Monday", "next Tuesday"), or with its clock time ("on friday at 3:30am",
    pinned as "on Friday 30 October at 3:30am", the day its Mentions chip shows: the owner, 2026-12-13)."""
    alone = _WEEKDAY_ALONE.match(found.text) if found.kind in ("date", "datetime") else None
    return alone if alone and bool(alone["at"] or alone["part"]) == (found.kind == "datetime") else None
