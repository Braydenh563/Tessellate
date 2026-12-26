"""The times, amounts and things of a note's numbered steps (Follow along): the recogniser's reading for that page.

`frontend/js/follow-along.js` splits a note into what you need and its steps; every reading of a time, an amount or a
unit in them is here (one reader, `scratchpad/reader_count.py`), and `POST /utilities/steps` is its one route.

The page's own readers, moved whole, so the patterns keep a browser's meaning: ASCII word boundaries and classes, `\\d`
written `[0-9]`, and the browser's wider idea of a space (`_spaces`). Standard library and `lazyre` only.
"""

from __future__ import annotations

import math
import re

from tessellate.core.lazyre import lazy_compile

#: What a browser's `\s` matches: a no-break space between a number and its unit is common in pasted recipes.
_WS = "\\t\\n\\v\\f\\r \\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff"


def _spaces(pattern: str) -> str:
    """`\\s` as the browser reads it, alone or first in a class (the only two ways these patterns write it)."""
    return pattern.replace(r"[\s", "[" + _WS).replace(r"\s", f"[{_WS}]")


def _rx(pattern: str, flags: int = 0):
    return lazy_compile(_spaces(pattern), re.ASCII | flags)


def _round(value: float) -> int:
    """Half goes up, as the page rounded."""
    return math.floor(value + 0.5)


# --- the times in a step ---------------------------------------------------------------------------

_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "forty-five": 45, "fifty": 50,
    "sixty": 60, "ninety": 90, "half an": 0.5, "half a": 0.5,
}
_N = r"[1-3]/[2-4]|[0-9]+(?:\.[0-9]+)?|half an?|" + "|".join(sorted((w for w in _WORDS if " " not in w), key=len, reverse=True))
_HALF = r"(?:\s*(½)|\s+(1/2)|\s+and\s+a\s+(half))?"
_SPAN = rf"({_N}){_HALF}(?:\s*(?:-|–|to|or)\s*(?:{_N}))?[\s-]*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\b"


def _after(*words: str) -> str:
    """A look behind for any of `words`: Python's must be one width each."""
    return "(?:" + "|".join(f"(?<={word})" for word in words) + ")"


#: One length in two or three parts, "1 hour 30 minutes" or "1 minute 30 seconds": minutes follow only hours, and
#: seconds only minutes, so "5 minutes, 10 minutes" stays two.
_LENGTH = (
    rf"{_SPAN}(\s+and\s+a\s+half)?"
    rf"(?:{_after('hour', 'hours', 'hr', 'hrs', 'half')}\s*(?:,|and)?\s*({_N})[\s-]*(?:minutes?|mins?)\b)?"
    rf"(?:{_after('minute', 'minutes', 'min', 'mins')}\s*(?:,|and)?\s*({_N})[\s-]*(?:seconds?|secs?)\b)?"
)
_EVERY = _rx(rf"\b(?:every|per|each)\s+{_LENGTH}", re.I)  # how often, not how long
_TIME = _rx(rf"(?<![\w./]){_LENGTH}(?!\s+(?:ago|earlier|a day))", re.I)

#: "30m" is as often metres as minutes, so h, m and s written against a number are a time only after a word that leads
#: to one (for, another, wait, rest, leave, or a cooking verb, with "about" and the like between), and not before "of",
#: "long", "away" and the like. Only lower case letters are spelled out (`_long_units`): "5M" is a size.
_LEAD = "(?:for|another|wait|rest|leave|bake|cook|simmer|boil|roast|fry|chill|prove|proof|soak|steep|microwave)"
_SHORT = _rx(
    rf"\b({_LEAD}\s+(?:(?:about|around|roughly|another|a further)\s+)?(?:[0-9]{{1,3}}\s?[-–]\s?)?)"
    r"((?:[0-9]{1,3}[hms]\b\s?)+)(?!\s*(?:of|long|wide|high|deep|away|apart|from)\b)",
    re.I,
)
_SHORT_ONE = _rx(r"([0-9]+)([hms])")
_UNIT_NAMES = {"h": "hours", "m": "minutes", "s": "seconds"}


def _long_units(match: re.Match[str]) -> str:
    return match[1] + _SHORT_ONE.sub(lambda m: f"{m[1]} {_UNIT_NAMES[m[2]]}", match[2])


#: Quarters of an hour and "2h 30m", as hours and minutes, in this order. A typed 1/4 or 3/4 before hours is its glyph
#: first: "1 1/4 hours" read as 1/4 of an hour.
_PLAIN = (
    (_rx(r"\b([0-9]{1,2})(?:h|hrs?)([0-9]{2})\b", re.I), lambda m: f"{m[1]} hours {m[2]} minutes"),
    (_SHORT, _long_units),
    (_rx(r"(?<![0-9/])([13])/4(?=\s*(?:of an\s+)?(?:hours?|hrs?)\b)", re.I), lambda m: "¼" if m[1] == "1" else "¾"),
    (
        _rx(r"\b([0-9]{1,2})(?:\s+and)?\s?([¼¾])\s?(?:hours?|hrs?)\b", re.I),
        lambda m: f"{m[1]} hour {15 if m[2] == '¼' else 45} minutes",
    ),
    (_rx(r"\bthree[\s-]quarters of an\s+hour\b|¾\s*(?:of an\s+)?hours?\b", re.I), lambda m: " 45 minutes"),
    (
        _rx(r"\b([0-9]{1,2}|an?|one|two|three) hours? and (a|three) quarters?\b", re.I),
        lambda m: f"{m[1]} hour {15 if m[2] == 'a' else 45} minutes",
    ),
    (_rx(r"\b(?:a )?quarter (?:of an )?hour\b|¼\s*(?:of an\s+)?hours?\b", re.I), lambda m: "15 minutes"),
    (
        _rx(r"\b([0-9]{1,2})\s?h(?:rs?|ours?)?\s?([0-9]{1,2})\s?(?:m|mins?|minutes?)\b", re.I),
        lambda m: f"{m[1]} hours {m[2]} minutes",
    ),
)


def _value(word: str) -> float:
    known = _WORDS.get(word.lower())
    if known is not None:
        return known
    if word[1:2] == "/":
        return int(word[0]) / int(word[2])
    return float(word)


def times(text: str) -> list[int]:
    """The times a step names, in seconds, each once; the shorter end of a range, so it is looked at in time."""
    for pattern, said in _PLAIN:
        text = pattern.sub(said, text)
    out: list[int] = []
    for m in _TIME.finditer(_EVERY.sub(";", text)):
        unit = {"h": 3600, "m": 60}.get(m[5][0].lower(), 1)
        if unit == 1 and m[1].lower() in ("a", "an", "one"):
            continue  # "wait a second"
        half = 0.5 if m[2] or m[3] or m[4] or m[6] else 0
        total = (_value(m[1]) + half) * unit + (_value(m[7]) * 60 if m[7] else 0) + (_value(m[8]) if m[8] else 0)
        if total > 90000:  # past a day whatever it rounds to; a run of digits is infinity
            continue
        seconds = _round(total)
        if 5 <= seconds <= 86400 and seconds not in out:
            out.append(seconds)
    return out


# --- amounts, for more or fewer ----------------------------------------------------------------------

_GLYPHS = {"¼": 1 / 4, "½": 1 / 2, "¾": 3 / 4, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 1 / 8}
#: One amount as written: "1 1/2", "3/4", "1½", "1,000", "1.5".
_AMOUNT = (
    r"(?:[0-9]+(?:\s+|-)[0-9]/[0-9]|[0-9]/[0-9]|(?:[0-9]+\s?)?[¼½¾⅓⅔⅛]"
    r"|(?!0[0-9])(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+(?:[.,][0-9]{1,2})?))"
)
#: And the far end of a range, with its unit said at both ends or once: "100g-150g", "½ to ¾".
_RANGE = rf"(?:(\s?(?:k?g|mg|[mc]?l|oz|lbs?|cups?|tbsp|tsp)\b)?(\s*[-–]\s*|\s+to\s+)({_AMOUNT}))?"
_NOT_AN_AMOUNT = (
    r"""(?!\s*-?\s*(?:°|[CFWVA]\b|(?:st|nd|rd|th|Ah|mAh|amps?|volts?|watts?|bar|psi)\b|cm\b|mm\b|inch|in\.|"|%|/|:))"""
    r"(?!\s*(?:[-–]|to\b)\s*[0-9¼½¾⅓⅔⅛])(?![0-9]|[.,][0-9])"
)
_LEADING = _rx(rf"^(\W{{0,3}}?)({_AMOUNT}){_RANGE}{_NOT_AN_AMOUNT}")
_MEASURED = _rx(
    rf"((?:^|[\s(,:]))({_AMOUNT}){_RANGE}"
    r"(?=\s?(?:k?g|mg|[mc]?l|litres?|liters?|tbsp|tsp|cups?|oz|lbs?|pints?|cloves?|tins?|cans?)\b)"
)
#: "two 400g tins": how many is the word, and the size of each stays.
_COUNTS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_COUNTED = _rx(rf"^(\W{{0,3}}?)({'|'.join(_COUNTS)})(?=\s)", re.I)

#: One amount said two ways, "225g/8oz" or "500g (1lb 2oz)": both are worked out. "1 tin (400g)" is one tin, and two are.
_UNIT = r"(?:k?g|mg|[mc]?l|fl\.? ?oz|oz|lbs?|litres?|liters?|pints?|cups?|tbsp|tsp)\b\.?"
_SAID = rf"(?:[0-9]+ )?[0-9.,/¼½¾⅓⅔⅛–-]+ ?{_UNIT}"
_PAIRED = _rx(rf"^\W{{0,3}}{_SAID}(?: ?[/(,+] ?| ){_SAID}(?: {_SAID})?", re.I)
_EACH = _rx(rf"(^|[^0-9.,/]/|[^0-9.,/])({_AMOUNT}){_RANGE}(?=\s?{_UNIT})", re.I)

_FRACTION = _rx(r"^(?:([0-9]+)(?:\s+|-))?([0-9])/([0-9])$")
_THOUSANDS = _rx(r",[0-9]{3}")


def _amount(words: str) -> float:
    """"1,000" is a thousand and "1,5" is one and a half."""
    return float((words.replace(",", "") if _THOUSANDS.search(words) else words.replace(",", ".")).strip() or 0)


def _value_of(words: str) -> float:
    """An `_AMOUNT` as a number: the whole, then the fraction written after it."""
    if fraction := _FRACTION.match(words):
        whole, top, bottom = fraction.groups()
        return float(whole or 0) + (int(top) / int(bottom) if int(bottom) else math.inf)
    glyph = _GLYPHS.get(words[-1])
    return float(words[:-1].strip() or 0) + glyph if glyph else _amount(words)


def _plain_number(value: float) -> str:
    return str(int(value)) if value == int(value) else repr(value)


def _amount_words(n: float) -> str:
    if n >= 100:
        return str(_round(n / 5) * 5)
    if n >= 20:
        return str(_round(n))
    whole = math.floor(n + 0.04)
    rest = n - whole
    if abs(rest) < 0.05:
        return str(whole)
    glyph = next((g for g, size in _GLYPHS.items() if abs(size - rest) < 0.04), "")
    return f"{whole or ''}{glyph}" if glyph else _plain_number(_round(n * 10) / 10)


def scaled(text: str, by: float) -> str:
    """An ingredient for more or fewer people: its first amount, "500g", "1 ½ cups", "2-3 cloves" or "Flour, 500g". An
    oven's heat or a tin's width is not one."""
    if by == 1:
        return text

    def times_by(words: str) -> str:
        value = _value_of(words) * by
        return _amount_words(value) if math.isfinite(value) else words  # a run of digits: left as written

    def swap(m: re.Match[str]) -> str:
        far = f"{m[3] or ''}{m[4]}{times_by(m[5])}" if m[4] else ""
        return f"{m[1]}{times_by(m[2])}{far}"

    def counted(m: re.Match[str]) -> str:
        word = m[2]
        n = (_COUNTS.index(word.lower()) + 1) * by
        said = _COUNTS[int(n) - 1] if n == int(n) and 1 <= n <= len(_COUNTS) else _amount_words(n)
        return m[1] + (said[:1].upper() + said[1:] if word[0] == word[0].upper() else said)

    if _COUNTED.search(text):
        return _COUNTED.sub(counted, text, count=1)
    if pair := _PAIRED.search(text):
        return _EACH.sub(swap, pair[0]) + text[pair.end():]
    return (_LEADING if _LEADING.search(text) else _MEASURED).sub(swap, text, count=1)


# --- how many it serves, and which things a step uses ------------------------------------------------

_SERVES = _rx(
    r"\b(serves|makes|feeds|servings|yields?)\b\s*:?\s*(?:about\s+)?([0-9]{1,3})\b"
    r"(?!\s*(?:min|hour|h\b|g\b|kg|ml|°|%))",
    re.I,
)


def serves(text: str) -> dict | None:
    """"Serves 4": the word as said, and the number."""
    found = _SERVES.search(text)
    if not found or not int(found[2]):
        return None
    return {"word": found[1].capitalize(), "n": int(found[2])}


#: Words that are no thing's name: how it is cut or how much of it. A past participle ("softened") is one too.
_NOT_A_THING = frozenset(
    "large small medium fresh fine finely roughly warm cold hot optional each more extra taste serve tbsp tsp "
    "cup cups gram grams pinch handful pack packs packet packets".split()
)
_ASIDE = _rx(r"\([^()]*\)")
_AFTER_NAME = _rx(r"[,;:]| (?:-|–|for|to) ", re.I)
_EITHER = _rx(r"\band\b|\bor\b|&", re.I)


def _words(text: str) -> list[str]:
    """The words of three letters or more, of any alphabet."""
    return [word for word in "".join(c if c.isalpha() else " " for c in text.lower()).split() if len(word) >= 3]


def _stem(word: str) -> str:
    if word.endswith("ies"):
        word = word[:-3] + "y"
    if word.endswith("oes"):
        word = word[:-3] + "o"
    return word.removesuffix("s")


def _things(need: str) -> list[list[str]]:
    """The names one listed line gives, each as its words: "200g strong flour" is strong, flour."""
    name = _AFTER_NAME.split(_ASIDE.sub(" ", need.split("\n", 1)[0]), maxsplit=1)[0]
    return [
        [_stem(w) for w in _words(part) if w not in _NOT_A_THING and not (len(w) >= 5 and w.endswith("ed"))]
        for part in _EITHER.split(name)
    ]


def uses(needs: list[str], steps: list[str]) -> list[list[int]]:
    """For each step, the places in `needs` of the things it names, by the last word of each. Of two that share it, icing
    sugar and caster sugar, the one the step names in full."""
    listed = [_things(need) for need in needs]
    out = []
    for step in steps:
        said = {_stem(word) for word in _words(step)}
        found = []
        for i, things in enumerate(listed):
            thing = next((words for words in things if words and words[-1] in said), None)
            if thing:
                found.append((i, thing[-1], all(word in said for word in thing)))
        whole = {last for _i, last, full in found if full}
        out.append([i for i, last, full in found if full or last not in whole])
    return out


# --- the whole page's reading ------------------------------------------------------------------------


def _one_line(text: str) -> str:
    """A listed thing with its lines under it, on one line."""
    first, *rest = text.split("\n")
    if not rest:
        return first
    parts = [first.rstrip(), *(line.strip() for line in rest[:-1]), rest[-1].lstrip()]
    return " ".join(part for i, part in enumerate(parts) if part or i in (0, len(parts) - 1))


def reading(text: str, steps: list[str], needs: list[str], n: int | None = None) -> dict:
    """What Follow along shows that takes reading: `text` is the whole note (for "Serves 4"), `n` the number now being
    served. `rows` and `names` are each need for that number, whole and by its first line."""
    said = serves(text) if needs else None
    by = n / said["n"] if said and n else 1
    return {
        "serves": said,
        "times": [times(step) for step in steps],
        "uses": uses(needs, steps),
        "measured": [bool(_MEASURED.search(step)) for step in steps],
        "rows": [scaled(_one_line(need), by) for need in needs],
        "names": [scaled(need.split("\n", 1)[0], by) for need in needs],
    }
