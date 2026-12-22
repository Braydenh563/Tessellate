"""The words round a figure that say it is no reading, or another day's: `kept_numbers` asks here before it keeps one.

A goal ("5k target 25:00", "75kg by June"), a change ("up 2kg"), a denial ("wasn't 1.2"), somebody else's quoted words
and a number from a past month are each a true figure beside the right name, and none is what the person's number was
today. When in doubt the figure is left alone: a series with a hole in it is right, one with a wish in it is not.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from re import Match

from tessellate.ai import recognise_units, recognise_windows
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
#: The value it had: "used to be 90kg", "90kg when I started", "back then".
_ONCE = lazy_compile(r"\bused to\b", 2)
_AT_FIRST = lazy_compile(
    r"\bwhen \w+ (?:first |last )?(?:started|began|joined|met|moved|bought|retired|married|was (?:\d|a |an |young|little|small|pregnant))"
    r"|\bat the (?:start|beginning|outset)(?! of)\b|\bto (?:start|begin) with\b|\bat first\b|\bback then\b|\bin those days\b|\boriginally\b", 2)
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


_DOTTED = lazy_compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(,\d{1,2}(?![\d,]|\.\d)|(?<=\.\d{3}\.\d{3})(?![\d.,]))")
_SPACED_THOUSANDS = lazy_compile(r"(?<=[£$€])\d{1,3}(?: \d{3})+(?![\d])")
#: Twelve hundred euros to one person, a litre of diesel to the next.
#: "£3 m" is three million, or three pounds and a word begun.
_EITHER = lazy_compile(r"€\s?\d{1,3}\.\d{3}(?![\d.,])|[£$€]\s?\d+(?:[.,]\d+)*\s[kmb]\b", 2)
_MINUS = lazy_compile(r"[−‑]|(?<!\S)–(?=\d)")

#: What stands in for a figure that is no one value (a range, a limit): `no_name` refuses whatever follows it.
UNREAD = "¤"
_NUM = r"[£$€]?\d+(?:[.,:/]\d+)*"
_UNIT = r"(?:\s?(°?\s?[^\W\d_]{1,10})(?![^\W_]))?"
#: Two figures with an arrow, "now", a dash, "to", "or" or a slash between them. The first may be in two parts ("12st 4lb").
_TWO = lazy_compile(
    rf"(?<![\w.,:/£$€+-])(?:(?P<whole>\d+(?:\.\d+)?\s?(?P<big>[^\W\d_]{{1,10}})\s?)(?=\d))?(?P<first>{_NUM}){_UNIT.replace('(°', '(?P<unit>°')}"
    rf"\s*(?P<mark>-+>|=+>|[→⟶➔➜➡]\ufe0f?|>|[-–—/]|\bto\b|\bor\b|,?\s*(?:(?:and|but)\s+)?\bnow\b(?:\s+(?:at|down\s+to|up\s+to))?)\s*(?P<second>{_NUM}){_UNIT.replace('(°', '(?P<other>°')}", 2)
_BETWEEN = lazy_compile(r"[-–—>/→⟶➔➜➡]|\b(?:to|or|now)\b", 2)
_LEADING = lazy_compile(r"\d+(?:\.\d+)?")
_BOUND = lazy_compile(rf"(?:(?<![-=])[<>≤≥]=?)\s*{_NUM}")
#: "Freezer - 18°C": the dash is a minus to one person and a colon to the next.
_COLD = lazy_compile(r"(?<=\s)[-–—]\s+(\d+(?:\.\d+)?)(?=\s?°|\s?[CF]\b)")
#: The same weight in the other unit: "82kg/180lb".
_TWICE = lazy_compile(r"(?<=[^\W\d_])\s?/\s?\d+(?:\.\d+)?\s?[^\W\d_]{1,10}\b")


def figures_only(text: str) -> str:
    """`text` at its own length with quoted words blanked, one kind of minus, and "82,4" and "1.200,5" as 82.4 and
    1,200.5, so an offset still points at what was written."""
    text = _SPACED_THOUSANDS.sub(lambda m: m.group(0).replace(" ", ","), text) if any(c in text for c in "£$€") else text
    text = _MINUS.sub("-", _QUOTED.sub(lambda m: " " * len(m.group(0)), text))
    text = _DOTTED.sub(lambda m: m.group(1).replace(".", ",") + m.group(2).replace(",", "."), text)
    text = _DECIMAL_COMMA.sub(r"\1.\2", text)
    return _EITHER.sub(lambda m: UNREAD * len(m.group(0)), text) if any(c in text for c in "£$€") else text


def one_value(text: str, phrases: list[tuple[int, int, str]]) -> str:
    """`text`, its times already blanked, at its own length with a change left as its new value ("84kg -> 82kg") and a
    range or a limit marked `UNREAD`. A day said before a change could be either value's, so then neither is kept."""
    if _BETWEEN.search(text):
        first_day = min((start for start, _, _ in phrases), default=len(text))
        #: Each pass takes one figure off the front of "84 -> 83 -> 82".
        for _ in range(8):
            text, changed = _TWO.subn(_settled(first_day), text)
            if not changed:
                break
        text = _COLD.sub(lambda m: UNREAD * len(m.group(0)), text)
    if "/" in text:
        text = _TWICE.sub(lambda m: " " * len(m.group(0)), text)
    return _BOUND.sub(lambda m: UNREAD * len(m.group(0)), text) if any(c in text for c in "<>≤≥") else text


def _settled(first_day: int) -> Callable[[Match[str]], str]:
    def settle(m: Match[str]) -> str:
        return _of_two(m, m.start() > first_day)

    return settle


def _of_two(m: Match[str], dated: bool) -> str:
    """What two figures with a mark between them leave: the second, neither, or both when they are two things."""
    unit, other = _plain(m["unit"]), _plain(m["other"])
    parted = bool(m["whole"]) and _one_kind(_plain(m["big"]), unit)
    if parted:
        unit = _plain(m["big"])
    begin = m.start() if parted or not m["whole"] else m.start("first")
    kept = m.string[m.start():begin]
    if _two_things(m, unit, other):
        return m.group(0)
    if _is_change(m):
        blank = " " if not dated else UNREAD
        return kept + blank * (m.start("second") - begin) + m.string[m.start("second"):m.end()]
    return kept + UNREAD * (m.end() - begin)


def _is_change(m: Match[str]) -> bool:
    return m["mark"][-1] not in "-–—/" and m["mark"].lower() not in ("to", "or")


def _two_things(m: Match[str], unit: str, other: str) -> bool:
    """ "5k - 31:20", "82kg - 65 bpm" and "Week 3 - 82kg": what stands either side of the mark is not one number."""
    if (":" in m["first"]) != (":" in m["second"]):
        return True
    if m["mark"] == "/":
        return not unit or unit != other  # "82kg/180lb" is one weight said twice, "82kg / 83kg" is neither
    if unit and other:
        return not _one_kind(unit, other)
    spaced = m.string[m.start("mark") - 1].isspace()
    return bool(other) and not unit and spaced and not _is_change(m) and not _near(m["first"], m["second"])


def _near(first: str, second: str) -> bool:
    """Whether two bare figures could be the ends of a range: "82 - 86 kg", and not "Week 3 - 82kg"."""
    a, b = (float(_LEADING.search(f).group(0)) for f in (first, second))
    return a <= b <= 2 * a


def _plain(unit: str | None) -> str:
    return (unit or "").replace(" ", "").lower()


def _one_kind(unit: str, other: str) -> bool:
    """Whether two units measure one thing: "kg" and "kg", "st" and "lb", "h" and the "m" of its minutes."""
    if unit == other:
        return True
    a, b = recognise_units.UNITS.get(unit), recognise_units.UNITS.get(other)
    return a is not None and b is not None and (a[0] == b[0] or (a[0] == "time" and other == "m"))


def no_name(before: str, *, pair: bool) -> bool:
    """Whether the words before a figure (and between a distance and its time) make it no reading."""
    if UNREAD in before:
        return True
    before = _AS_EVER.sub(" ", before)
    if ADVICE.intersection(w.lower() for w in _WORDS.findall(before)):
        return True
    return bool(_AIMED.search(before) or _ONCE.search(before) or _DENIED.search(before) or not pair and _MOVED.search(before))


def no_value(rest: str, *, settled: bool) -> bool:
    """Whether the words after a figure make it a wish or a change. `settled`: a blood pressure or a stopwatch time,
    which is a value whatever is said of it ("31:20, faster than last week")."""
    if not settled and _MOVED_AFTER.match(rest) or _AT_FIRST.search(rest):
        return True
    return bool(_HOPED.search(_THEN.split(_AS_EVER.sub(" ", rest), maxsplit=1)[0]))


# --- the day a clause names -------------------------------------------------------------------

#: The word before a time that only compares with it: "down on last week", "the same as Monday".
_BESIDE = frozenset("since as than vs versus like unlike with until till".split())
_COMPARED = lazy_compile(r"\b(?:up|down|better|worse|same|over|\w+er) (?:on|to|from)(?: the)?\s*$", 2)
_NOT_THEN = frozenset("by from".split())
_LEAD = frozenset(("the", "a", "of", "end"))
#: What may stand between a figure and its day: "130/80 again on Monday".
_NEAR = frozenset("again as on in at by for from the a my of taken measured before until till back this after breakfast lunch dinner tea bed waking work gym".split())


def days_back(phrase: str, before: str, on: date) -> int | None:
    """How many days before `on` a time phrase puts a reading: 0 for today or a time it is only compared with, None
    for one that gives no day ("last year", "in March", a 3/12 that could be two) or is still to come ("by June")."""
    if not phrase:
        return None
    lead = next((w for w in reversed(before.lower().split()) if w not in _LEAD), "")
    if before.lower().split()[-2:] == ["as", "of"]:
        lead = ""  # "82kg as of Monday" is Monday's, where "same as Monday" is not
    opens = phrase.split(maxsplit=1)[0].lower()
    if lead in _BESIDE or opens in ("since", "until", "till") or _COMPARED.search(before):
        return 0
    if opens in _NOT_THEN or lead in _NOT_THEN:
        return None
    return _gap(phrase, on, beside=bool({lead, opens} & {"before", "after"}))


def _gap(phrase: str, on: date, *, beside: bool) -> int | None:
    span = recognise_windows.span(phrase, on, "past")
    if span is None or span[0] <= on <= span[1]:
        return 0
    if span[0] != span[1] or span[0] > on:
        return None
    if beside:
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
