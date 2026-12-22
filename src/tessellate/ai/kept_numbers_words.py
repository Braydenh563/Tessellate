"""The words round a figure that say it is no reading, or another day's: `kept_numbers` asks here before it keeps one.

A goal ("5k target 25:00", "75kg by June"), a change ("up 2kg"), a denial ("wasn't 1.2"), somebody else's quoted words
and a number from a past month are each a true figure beside the right name, and none is what the person's number was
today. When in doubt the figure is left alone: a series with a hole in it is right, one with a wish in it is not.
"""

from __future__ import annotations

from datetime import date

from tessellate.ai import recognise_windows
from tessellate.core.lazyre import lazy_compile

#: Words that make the clause advice, a plan, a limit or an old value, never today's reading.
ADVICE = frozenset(
    "should must would could might may shall will target aim aims goal goals limit max maximum min minimum under below above over if when until unless need "
    "needs needed want wants wanted ideal normal usual usually average budget estimate estimated quote quoted keep supposed recommended "
    "next last previous previously every each per never no nor than says said "
    "plan plans planned planning hope hopes hoped hoping aiming dream "
    #: Asking, telling and instructions: "what is 15% of", "remind me in 20 minutes", "bake 50 minutes".
    "you what who how there then else between many another remind convert translate make find found add bake cook simmer roast grill fry prove preheat oven boil "
    "chill mix stir buy try".split()
)
_WORDS = lazy_compile(r"[^\W\d_]+")
#: "as planned", "than usual": the plan and the habit are the comparison, not the figure.
_AS_EVER = lazy_compile(r"\bas (?:planned|hoped|usual|normal|ever)\b", 2)
_AIMED = lazy_compile(r"\b(?:try|tried|trying|go|going|training|shooting|push|pushing) (?:for|to)\b", 2)
_DENIED = lazy_compile(
    r"\b\w+n['’]t\b|\b(?:wasnt|isnt|didnt|hasnt|havent|doesnt|dont|wont|couldnt|cant|cannot|arent|werent)\b"
    r"|\bnot(?:\s+(?:quite|yet|even|at|really|just|the|a|an|been|be|exactly))*[\s:=]*$", 2)
#: The figure is how far it moved: "up 2kg", "down by about 1.5kg", "gain 2kg". "Up to 82kg" is where it got to.
_MOVED = lazy_compile(
    r"\b(?:up|down|gain(?:ed|s)?|los[ts]|lose|loss|dropped|rose|risen|fell|fallen|increased?|decreased?|reduced|improved|shaved|off|more|less|extra|plus|"
    r"minus|from|changed?|difference|slower|faster|quicker|longer|shorter|heavier|lighter|higher|lower)"
    r"(?:\s+(?:by|of|about|around|roughly|nearly|almost|just|only|a|an|the|on|in|this|is|was))*[\s:=]*$", 2)
_MOVED_AFTER = lazy_compile(
    r"^\W*(?:(?:heavier|lighter|faster|slower|quicker|higher|lower|longer|shorter|less|more(?!\s+or\s+less)|extra|gained|lost|off)\b"
    r"|(?:up|down)\b(?=\s*$|\s{2,}|\s+(?:on|since|this|than|in)\b))", 2)
#: Where what follows a figure stops being about it.
_THEN = lazy_compile(r"\b(?:but|and|so|because|then|while|which|when|after|needs?)\b", 2)
_HOPED = lazy_compile(
    r"\b(?:would|could|might|goals?|targets?|aims?|aiming|plan|planned|hope[ds]?|hoping|ideal|ideally|if|unless|limit|max|maximum|should(?!\D*\d)"
    r"|by (?:then|spring|summer|autumn|winter))\b", 2)
#: Quoted words with a name and a figure in them are somebody's, and whose is not said.
_QUOTED = lazy_compile(r"(?:(?<=[\s(])|^)\"(?=\S)[^\"\n]*[^\W\d_]{2}[^\"\n]*\d[^\"\n]*\"|“[^”\n]*[^\W\d_]{2}[^”\n]*\d[^”\n]*”")
_DECIMAL_COMMA = lazy_compile(r"(?<![\d.,/])(\d{1,4}),(\d{1,2})(?![\d,]|\.\d)")


def figures_only(text: str) -> str:
    """`text` at its own length with quoted words blanked and "82,4" as 82.4, so an offset still points at what was written."""
    text = _QUOTED.sub(lambda m: " " * len(m.group(0)), text)
    return _DECIMAL_COMMA.sub(r"\1.\2", text)


def no_name(before: str, *, pair: bool) -> bool:
    """Whether the words before a figure (and between a distance and its time) make it no reading."""
    before = _AS_EVER.sub(" ", before)
    if ADVICE.intersection(w.lower() for w in _WORDS.findall(before)):
        return True
    return bool(_AIMED.search(before) or _DENIED.search(before) or not pair and _MOVED.search(before))


def no_value(rest: str, *, settled: bool) -> bool:
    """Whether the words after a figure make it a wish or a change. `settled`: a blood pressure or a stopwatch time,
    which is a value whatever is said of it ("31:20, faster than last week")."""
    if not settled and _MOVED_AFTER.match(rest):
        return True
    return bool(_HOPED.search(_THEN.split(_AS_EVER.sub(" ", rest), maxsplit=1)[0]))


# --- the day a clause names -------------------------------------------------------------------

#: The word before a time that only compares with it: "down on last week", "the same as Monday".
_BESIDE = frozenset("since as than vs versus like unlike with until till".split())
_COMPARED = lazy_compile(r"\b(?:up|down|better|worse|same|over|\w+er) (?:on|to|from)(?: the)?\s*$", 2)
_NOT_THEN = frozenset("by from".split())
_LEAD = frozenset(("the", "a", "of", "end"))
#: What may stand between a figure and its day: "130/80 again on Monday".
_NEAR = frozenset("again on in at by for from the a my of taken measured before until till back this after breakfast lunch dinner tea bed waking work gym".split())


def days_back(phrase: str, before: str, on: date) -> int | None:
    """How many days before `on` a time phrase puts a reading: 0 for today or a time it is only compared with, None
    for one that gives no day ("last year", "in March") or is still to come ("by June")."""
    lead = next((w for w in reversed(before.lower().split()) if w not in _LEAD), "")
    opens = phrase.split(maxsplit=1)[0].lower()
    if lead in _BESIDE or opens in ("since", "until", "till") or _COMPARED.search(before):
        return 0
    if opens in _NOT_THEN or lead in _NOT_THEN:
        return None
    span = recognise_windows.span(phrase, on, "past")
    if span is None or span[0] <= on <= span[1]:
        return 0
    if span[0] != span[1] or span[0] > on:
        return None
    if {lead, opens} & {"before", "after"}:
        return 0  # "the day before yesterday" is one phrase; "before Monday" names no day
    gap = (on - span[0]).days
    return 0 if gap == 1 and "night" in phrase.lower() else gap  # last night's sleep is this morning's note


def day_named(part: str, figure: tuple[int, int], phrases: list[tuple[int, int, str]], on: date) -> int | None:
    """The days back the phrases of one clause put its figure: one before the figure, or right after it."""
    for start, end, phrase in phrases:
        if start < figure[0]:
            said = days_back(phrase, part[:start], on)
        elif _NEAR.issuperset(w.lower() for w in _WORDS.findall(part[figure[1]:start])):
            said = days_back(phrase, part[figure[1]:start], on)
        else:
            continue
        if said != 0:
            return said
    return 0
