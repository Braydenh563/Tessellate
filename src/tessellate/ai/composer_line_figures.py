"""The figures the lines of an answer hold, each with its unit, so the turn after can weigh and add them (L-chat-3671):
"total them", "how many of them are over 10", "which is cheapest" and "which was fastest" over
"Spotify 11.99 a month", "21 December, 5 km, 29:00" or "Blue Haven $640"."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from tessellate.core.calendar_words import MONTHS_SHORT_LOWER
from tessellate.core.lazyre import lazy_compile

_MONTH = rf"(?:{'|'.join(MONTHS_SHORT_LOWER)})[a-z]*"
#: What holds digits and is no figure: a day, a clock time.
_NO_FIGURE = lazy_compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)? {_MONTH}\b(?:,? \d{{4}}\b)?|\b{_MONTH} \d{{1,2}}(?:st|nd|rd|th)?\b(?:,? \d{{4}}\b)?|\b\d{{1,2}}(?:[:.]\d\d)?\s?[ap]m\b|\bat \d{{1,2}}:\d\d\b", re.I)
_CLOCKED = lazy_compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,3}):(\d\d)(?![\d:])")
_LASTED = lazy_compile(r"\b(?:(\d{1,2})\s?(?:h|hrs?|hours?)\s?)?(\d{1,3})\s?(?:m|mins?|minutes?)\b", re.I)
_FAR = lazy_compile(r"\b(\d{1,4}(?:\.\d+)?)\s?(km|k|miles?|mi)\b", re.I)
_PRICE = lazy_compile(r"([$£€¥])\s?(\d[\d,]*(?:\.\d+)?)")
#: "Spotify 11.99 a month", "Rent 650": a label, then its number, with nothing after but what it is per.
_LABELLED = lazy_compile(r"^[A-Za-z][\w' &/-]{0,40}?[: ]\s?(\d[\d,]*(?:\.\d+)?)(?: (?:a|per|each) \w+)?\W*$")


@dataclass(frozen=True)
class Figure:
    value: float
    unit: str  # "$", "£", "" for a bare number, "km", "mi", "time" in seconds


def _number(text: str) -> float:
    return float(text.replace(",", ""))


def of(line: str) -> list[Figure]:
    """The line's figures: its price, its distance and how long it took, or the one number after its label."""
    text = _NO_FIGURE.sub(" ", line).strip(" ,")
    out = [Figure(_number(m[2]), m[1]) for m in _PRICE.finditer(text)]
    out += [Figure(float(m[1]), "km" if m[2].lower().startswith("k") else "mi") for m in _FAR.finditer(text)]
    if found := _CLOCKED.search(text):
        out.append(Figure(int(found[1] or 0) * 3600 + int(found[2]) * 60 + int(found[3]), "time"))
    elif found := _LASTED.search(text):
        out.append(Figure(int(found[1] or 0) * 3600 + int(found[2]) * 60, "time"))
    if not out and (found := _LABELLED.match(text)):
        out.append(Figure(_number(found[1]), ""))
    return out


def said(value: float, unit: str) -> str:
    """A figure as an answer writes it: "$1,220", "33.48", "13 km", "1:12:00"."""
    if unit == "time":
        hours, rest = divmod(int(round(value)), 3600)
        return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"
    number = f"{value:,.2f}"
    number = number[:-3] if number.endswith(".00") else number
    return f"{number.rstrip('0')} {unit}" if unit in ("km", "mi") and "." in number else f"{number} {unit}" if unit in ("km", "mi") else f"{unit}{number}"


def by_unit(lines: list[str]) -> dict[str, list[tuple[str, float]]]:
    """Each unit two lines or more give once, with (the line, its figure), in the order the lines give them."""
    out: dict[str, list[tuple[str, float]]] = {}
    for line in lines:
        held = of(line)
        for figure in held:
            if sum(f.unit == figure.unit for f in held) == 1:
                out.setdefault(figure.unit, []).append((line, figure.value))
    return {unit: rows for unit, rows in out.items() if len(rows) > 1}


def _money(units: dict) -> str | None:
    return next((u for u in units if u in ("$", "£", "€", "¥", "")), None)


def _paces(units: dict[str, list[tuple[str, float]]]) -> list[tuple[str, float]]:
    took = dict(units.get("time", []))
    far = next((units[u] for u in ("km", "mi") if u in units), [])
    return [(line, took[line] / d) for line, d in far if d and line in took]


def measure(word: str, lines: list[str]) -> tuple[list[tuple[str, float]], Callable[[float], str], bool] | None:
    """What a superlative weighs over the lines: (each line's figure, how it is said, whether the least wins)."""
    units = by_unit(lines)
    if word in _QUICK:
        apart = "km" if "km" in units else "mile"
        return (rows, lambda v: f"{said(v, 'time')} a {apart}", _QUICK[word]) if len(rows := _paces(units)) > 1 else None
    if word in _PRICED:
        unit = _money(units)
    else:
        unit = next(iter(units), None) if word not in _LENGTHS else next((u for u in ("km", "mi", "time") if u in units), None)
    return None if unit is None else (units[unit], lambda v: said(v, unit), _LEAST.get(word, False))


#: The words, and whether the least of what they weigh wins.
_QUICK = {"fastest": True, "faster": True, "quickest": True, "quicker": True, "slowest": False, "slower": False}
_PRICED = frozenset({"cheapest", "cheaper", "least expensive", "most expensive", "dearest", "dearer", "priciest", "pricier"})
_LENGTHS = frozenset({"longest", "longer", "shortest", "shorter", "furthest", "farthest"})
_LEAST = dict.fromkeys(("cheapest", "cheaper", "least expensive", "shortest", "shorter", "smallest", "smaller", "lowest", "lower", "least"), True)
WORDS = tuple(sorted({*_QUICK, *_PRICED, *_LENGTHS, *_LEAST, "biggest", "bigger", "largest", "larger", "highest", "higher", "most"}, key=len, reverse=True))
