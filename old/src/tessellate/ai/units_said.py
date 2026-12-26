"""Numbers and units said in words for `utilities.py`'s conversions, and the
compound amounts and paired conversions (L-chat-388): "3 hours 20 minutes to
minutes", "convert 250 g to ounces and 175 celsius to fahrenheit".

It reads nothing from `utilities`, which imports it, so the two never form a
cycle; the compiled conversion patterns are passed in.
"""

from __future__ import annotations

import re

from tessellate.ai.recognise_units import UNITS as _UNITS


def _number(raw: str) -> float:
    return float(raw.replace(",", "."))


def _said(value: float) -> str:
    """A value to say: whole numbers whole, else to two places, never "-0"."""
    if abs(value) >= 1000:
        return f"{value:,.0f}" if abs(value - round(value)) < 0.05 else f"{value:,.1f}"
    if abs(value - round(value)) < 0.005:
        return str(int(round(value))) if round(value) else "0"
    return f"{value:.2f}".rstrip("0").rstrip(".") if abs(value) >= 0.01 else f"{value:.4g}"


_SINGULAR = {"inches": "inch", "feet": "foot", "stone": "stone"}


def _one(value: float, name: str) -> str:
    """A unit's name agreeing with its number: "1 litre", "2 litres"."""
    if _said(value) not in ("1", "-1") or name.startswith("°") or name == "K":
        return name
    head, _, rest = name.partition(" ")
    if name in _SINGULAR:
        return _SINGULAR[name]
    if head.endswith("s") and head not in ("US", "UK"):
        return " ".join(filter(None, (head[:-1], rest)))
    if head in ("US", "UK") and rest.endswith("s"):
        return f"{head} {rest[:-1]}"
    return name


def _unit(name: str) -> tuple:
    return _UNITS[name.lower()] if name.lower() in _UNITS else _UNITS[name]


def compound(match: re.Match) -> list[tuple] | None:
    """"3 hours 20 minutes to minutes": both parts in the one dimension asked for, added, then converted."""
    raw1, src1, raw2, src2, dst = match.groups()
    a, c, b = _unit(src1), _unit(src2), _unit(dst)
    if not (a[0] == c[0] == b[0]) or a[0] == "temperature" or "tons" in (a[2], b[2], c[2]):
        return None
    v1, v2 = _number(raw1), _number(raw2)
    result = (v1 * a[1] + v2 * c[1]) / b[1]
    said = f"{_said(v1)} {_one(v1, a[2])} {_said(v2)} {_one(v2, c[2])}"
    return [
        ("computed", f"{said} is {_said(result)} {_one(result, b[2])}."),
        ("computed", f"\nRead as {said} in {b[2]}."),
    ]


def pair(text: str, patterns: tuple) -> tuple[str, str] | None:
    """"Convert 250 g to ounces and 175 degrees celsius to fahrenheit": two conversions in one question, each
    matching the plain or the compound conversion pattern."""
    words = text.split()
    start = 1 if words[:1] and words[0].lower() == "convert" else 0
    lead = "convert " if start else ""
    #: Split on the first "and" by words, not by a regex that reads a run of spaces twice (CodeQL: polynomial regex).
    at = next((i for i in range(start + 1, len(words) - 1) if words[i].lower() == "and"), None)
    if at is None:
        return None
    rest = words[at + 1:]
    if len(rest) > 1 and rest[0].lower() == "convert":
        rest = rest[1:]
    halves = (lead + " ".join(words[start:at]), lead + " ".join(rest))
    return halves if all(patterns[0].match(h) or patterns[3].match(h) for h in halves) else None
