"""What a note's own amounts add up to, said beside the note when a total is asked for.

"How much is my trip budget in total?" over "120 pounds for petrol, 80 pounds for food": a real 1.5B read both figures out
and never added them in two runs of two (2026-12-26). The sum is the app's to do; the model only has to say it.
"""

from __future__ import annotations

import re

from tessellate.ai import recognise
from tessellate.ai.recognise_units import CURRENCY_NAMES

_ASKED = re.compile(r"\b(?:total|altogether|all together|all told|add(?:s|ed)? up|sum of)\b", re.I)
_SIGNS = frozenset("$£€¥")
#: `recognise.measures` leaves money said in words alone ("pounds" may be a weight), so it is read here, by the word the note uses.
_WORDS = "|".join(sorted((re.escape(name) for name in CURRENCY_NAMES if name not in _SIGNS), key=len, reverse=True))
_IN_WORDS = re.compile(rf"(?<![\w.,])(\d{{1,9}}(?:,\d{{3}})*(?:\.\d{{1,2}})?) ({_WORDS})\b", re.I)
#: The note has its own total, or figures that are parts of one another: adding them would be wrong.
_NOT_A_LIST = re.compile(r"\b(?:total|altogether|in all|left|remaining|instead|was|from|of (?:the|which)|per|each|a (?:day|week|month|year))\b", re.I)


def _amounts(content: str) -> list[tuple[float, str]]:
    in_words = [(float(n.replace(",", "")), unit.lower()) for n, unit in _IN_WORDS.findall(content)]
    return in_words or [(value, unit) for dimension, value, unit, *_ in recognise.measures(content) if dimension == "money"]


def hint(question: str, content: str) -> str:
    """" (its amounts add up to 200 pounds)", or "" when no total is asked for or the note is no plain list of amounts."""
    if not _ASKED.search(question or "") or _NOT_A_LIST.search(content or ""):
        return ""
    found = _amounts(content or "")
    if len(found) < 2 or len({unit for _value, unit in found}) != 1:
        return ""
    unit, total = found[0][1], sum(value for value, _unit in found)
    said = f"{total:,.0f}" if total == int(total) else f"{total:,.2f}"
    return f" (its amounts add up to {unit}{said})" if unit in _SIGNS else f" (its amounts add up to {said} {unit})"
