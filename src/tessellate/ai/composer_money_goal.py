"""Whether a sentence holds a savings figure, kept out of composer_money, which sits at its line cap. How far
that goal is from what is saved, and whether the latest run was faster, are `composer_worked`'s."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_GOAL_WORD = lazy_compile(r"\b(?:goal|target|aim)s?\b", re.I)
_BARE_FIGURE = lazy_compile(r"(?<![\w.,])(?P<sign>[$£€¥]?)(?P<n>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{3,}(?:\.\d+)?)(?![\w,]|\.\d)", re.I)
_MONTH_BEFORE = lazy_compile(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+$", re.I)
SAVED_WORD = lazy_compile(r"\b(?:saved|savings|balance|banked|put away|put aside|so far)\b", re.I)


def figures(text: str) -> list[tuple[str, float]]:
    """The amounts in a sentence that writes a sum without a currency sign ("6,200 in savings"); a year after a month is no amount."""
    found = []
    for m in _BARE_FIGURE.finditer(text):
        value = float(m["n"].replace(",", ""))
        if not (_MONTH_BEFORE.search(text[:m.start()]) and 1900 <= value <= 2100):
            found.append((m["sign"], value))
    return found


def holds_savings(text: str) -> bool:
    """A sentence with a saved or goal word and a bare sum."""
    return bool((SAVED_WORD.search(text) or _GOAL_WORD.search(text)) and figures(text))
