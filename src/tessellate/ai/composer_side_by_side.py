"""Two notes on one thing, side by side ("compare my two runs"), and which is
the quicker when both give a time, or the cheaper when both give a price (audit 1029 C36, L-chat-487, L-chat-637).
Read by `composer_slots._pair`."""

from __future__ import annotations

import re

from tessellate.ai import composer_lists, recognise
from tessellate.core.lazyre import lazy_compile

_DURATION = lazy_compile(r"(?<!at )\b(\d{1,3}):([0-5]\d)\b(?!\s*(?:am|pm))", re.I)


def say(out, named: list, low: str) -> None:  # noqa: ANN001
    #: "my two voice memo ideas" already names what the two are: no "ideas notes".
    noun = low if low.endswith("s") else f"{low} notes"
    out.lines.append(f"Your two {noun}, side by side:")
    priced = [_priced(view) for view in named[:2]]
    for view, price in zip(named[:2], priced, strict=True):
        first = next((x for x in view.sentences if x.kind in ("prose", "item", "task")), None)
        #: A note with no title is its sentence, said once, not a cut of it as its label too (L-chat-637).
        line = f"- {first.text.strip()}" if first and not view.titled else f"- {composer_lists._title(view)}: {first.text.strip() if first else 'empty'}"  # noqa: SLF001
        #: The price both give is what there is to compare, wherever in its note it stands.
        if all(priced) and first is not None and price[0] is not first:
            line += f" {price[0].text.strip()}"
        out.lines.append(line)
        if first is not None:
            composer_lists._cite(out, view, first, line)  # noqa: SLF001
    if verdict := _quicker(named[:2]) or _cheaper(named[:2], priced):
        out.lines.append(verdict)


_PER = lazy_compile(r"^\s*(?:/|(?:a|per|each|every)\s+)(\w+)", re.I)


def _priced(view) -> tuple | None:  # noqa: ANN001
    """(the sentence, value, sign, period, as written) of the one price a note gives, or None for none or several."""
    found = [(s, m) for s in view.sentences for m in recognise.measures(s.text) if m[0] == "money"]
    if len(found) != 1:
        return None
    sentence, measure = found[0]
    _, value, sign, start = measure
    end = measure.end
    per = _PER.match(sentence.text[end:])
    return sentence, value, sign, per[1].casefold() if per else "", sentence.text[start:end].strip() + (f" a {per[1].casefold()}" if per else "")


def _cheaper(two: list, priced: list) -> str:
    """Which costs less, when both give one price in the same money for the same time."""
    if not all(priced) or priced[0][2:4] != priced[1][2:4] or priced[0][1] == priced[1][1]:
        return ""
    low = 0 if priced[0][1] < priced[1][1] else 1
    if not all(v.titled for v in two):
        return f"The one at {priced[low][4]} is the cheaper, against {priced[1 - low][4]}."
    return f"{composer_lists._title(two[low])} is the cheaper, {priced[low][4]} against {priced[1 - low][4]}."  # noqa: SLF001


def _quicker(two: list) -> str:
    """Word count is no verdict (L-chat-487); a time both sides give ("27:40", "29:10") is."""
    took = [_DURATION.search(str(v.note.get("content") or "")) for v in two]
    if not all(took) or took[0][0] == took[1][0]:
        return ""
    quick = 0 if int(took[0][1]) * 60 + int(took[0][2]) < int(took[1][1]) * 60 + int(took[1][2]) else 1
    if all(v.titled for v in two):
        return f"{composer_lists._title(two[quick])} is the quicker, {took[quick][0]} to {took[1 - quick][0]}."  # noqa: SLF001
    return f"The one that took {took[quick][0]} is the quicker, {took[quick][0]} to {took[1 - quick][0]}."
