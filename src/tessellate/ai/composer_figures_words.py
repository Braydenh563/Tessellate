"""The words of a figure question, made ready for the readers: one spelling of numbers, money and lengths of time."""

from __future__ import annotations

import re
from fractions import Fraction

from tessellate.ai import utilities
from tessellate.ai.composer_story_sums import _say

N = r"(\d+(?:\.\d+)?)"
MONEY = rf"(?:[$£€]\s?)?{N}"
_TEENS = "|".join(sorted((w for w, v in utilities._WORD_VALUE.items() if v < 20), key=len, reverse=True))
_TENS = "|".join(w for w, v in utilities._WORD_VALUE.items() if v >= 20)
_SPOKEN = re.compile(rf"\b(?:(?P<tens>{_TENS})(?:[ -](?P<unit>one|two|three|four|five|six|seven|eight|nine))?|(?P<teen>{_TEENS}))\b(?: (?P<big>hundred|thousand)\b)?")


def _spoken(found: re.Match) -> str:
    if found["teen"] == "one" and not found["big"]:
        return found[0]  # "another one" is no figure
    value = utilities._WORD_VALUE[found["teen"] or found["tens"]] + utilities._WORD_VALUE.get(found["unit"] or "zero", 0)
    return str(value * {"hundred": 100, "thousand": 1000, None: 1}[found["big"]])


def said(question: str) -> str:
    """Lower case, number words as digits, no thousands commas, no closing marks."""
    low = " ".join(question.lower().replace("’", "'").replace("−", "-").split())
    low = re.sub(r"(?<=\d),(?=\d{3}\b)", "", low)
    low = _SPOKEN.sub(_spoken, low)
    low = re.sub(r"\b(\d+) and a half\b", r"\1.5", low)
    return re.sub(r"(?:[\s,]+(?:please|pls|thanks|thank you))?[\s?!.]*$", "", low)


def figures(low: str) -> list[float]:
    return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", low)]


def only(low: str, *used: float) -> bool:
    """Whether the ask holds these figures and no others: a figure left over means the ask was not understood."""
    return sorted(figures(low)) == sorted(float(u) for u in used)


def say(value: float) -> str:
    return _say(float(value))


def money(low: str, value: float) -> str:
    """A sum of money, to the penny when it has pence, under the sign the person used."""
    sign = next((s for s in "$£€" if s in low), "")
    value = float(value)
    return f"{sign}{value:,.2f}" if round(value, 2) % 1 else f"{sign}{say(value)}"


def plural(count: float, word: str) -> str:
    return f"{say(count)} {word}{'' if count == 1 else 's'}"


_HOURS = re.compile(rf"\b{N} ?(?:hours?|hrs?|h)\b(?:,? (?:and )?{N} ?(?:minutes?|mins?|m)\b)?|\b{N} ?(?:minutes?|mins?)\b")


def duration(low: str) -> tuple[float, str, list[float]] | None:
    """(minutes, the words, the figures in them) of the one length of time said; None when there is none or two."""
    found = list(_HOURS.finditer(low))
    if len(found) != 1:
        return None
    hours, extra, alone = found[0].groups()
    minutes = float(hours or 0) * 60 + float(extra or alone or 0)
    return minutes, found[0][0], [float(v) for v in (hours, extra, alone) if v]


def lasting(minutes: float) -> str:
    hours, rest = divmod(round(minutes), 60)
    parts = ([plural(hours, "hour")] if hours else []) + ([plural(rest, "minute")] if rest or not hours else [])
    return " ".join(parts)


def mixed(value: Fraction) -> str:
    """An amount as a cook writes it: 3/4, 1 1/2; a decimal when the fraction is an awkward one."""
    if value.denominator == 1:
        return str(value.numerator)
    if value.denominator > 16:
        return say(float(value))
    whole, rest = divmod(value.numerator, value.denominator)
    return f"{whole} {rest}/{value.denominator}" if whole else f"{rest}/{value.denominator}"
