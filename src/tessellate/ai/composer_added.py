"""What a note's own amounts add up to, said beside the note when a total is asked for.

"How much is my trip budget in total?" over "120 pounds for petrol, 80 pounds for food": a real 1.5B read both figures out
and never added them in two runs of two (2026-12-26). The sum is the app's to do; the model only has to say it.
"""

from __future__ import annotations

import re

from tessellate.ai import recognise, recognise_units

_ASKED = re.compile(r"\b(?:total|altogether|all together|all told|add(?:s|ed)? up|sum of)\b", re.I)
#: The note has its own total, or figures that are parts of one another: adding them would be wrong.
_NOT_A_LIST = re.compile(r"\b(?:total|altogether|in all|left|remaining|instead|was|from|of (?:the|which)|or|options?|quot\w*|s(?:ell|old)|earn\w*|income|salary|wages?|refund\w*|deposits?|balance|ow(?:e|es|ed|ing)|due|discount\w*|goal|target|limit|up to|per|each|a (?:day|night|week|month|year))\b|\d ?[x×]|[x×] ?[$£€¥\d]", re.I)

#: A budget or a price beside what was spent of it: one is part of the other.
_PLANNED = re.compile(r"\b(?:budget\w*|costs?|pric\w+)\b", re.I)
_DONE = re.compile(r"\b(?:spent|paid|bought)\b", re.I)


def _wants_a_total(question: str, content: str) -> bool:
    return bool(_ASKED.search(question)) and not _NOT_A_LIST.search(content) and not (_PLANNED.search(content) and _DONE.search(content))


def _amounts(question: str, content: str) -> list[tuple[float, str]]:
    """(amount, unit) of each sum in the note, the unit as the note says it: "pounds" or "£"."""
    worded = recognise_units.worded_money(content, question)
    if worded:
        return [(value, content[start:end].split()[-1].lower()) for _sign, value, start, end in worded]
    return [(value, unit) for dimension, value, unit, *_ in recognise.measures(content) if dimension == "money"]


def of_list(question: str, content: str) -> tuple[str, float] | None:
    """`(unit, sum)` of a plain list of amounts when a total is asked for, else None."""
    if not _wants_a_total(question or "", content or ""):
        return None
    found = _amounts(question, content)
    if len(found) < 2 or len({unit for _value, unit in found}) != 1:
        return None
    return found[0][1], sum(value for value, _unit in found)


def hint(question: str, content: str) -> str:
    """" (its amounts add up to 200 pounds)", or "" when no total is asked for or the note is no plain list of amounts."""
    found = of_list(question, content)
    return f" (its amounts add up to {worded(*found)})" if found else ""


def worded(unit: str, total: float) -> str:
    """A sum in the note's own unit: "£200", "200 pounds"."""
    said = f"{total:,.0f}" if total == int(total) else f"{total:,.2f}"
    return f"{said} {unit}" if unit.isalpha() else f"{unit}{said}"
