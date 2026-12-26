"""A subject word read as the unit codes the notes use for it (L-chat-3670).

A student asks "what do I need to study for accounting" while every note says
ACC2100: no note said accounting, so the search and the readers found nothing.
A unit code's letters name its subject the same way at most universities;
only codes the notes themselves hold are used, so nothing is invented."""

from __future__ import annotations

import re
from collections.abc import Iterable

#: Unit code letters, and the words a person calls that subject by.
_SUBJECTS: dict[str, tuple[str, ...]] = {
    "ACC": ("accounting", "accountancy", "accounts"), "ACCT": ("accounting", "accountancy", "accounts"),
    "STAT": ("statistics", "stats"), "COMP": ("computing", "computer science", "programming", "coding"),
    "INFO": ("information technology", "info tech", "it"), "ECON": ("economics", "econ"), "FINC": ("finance",),
    "FIN": ("finance",), "MKTG": ("marketing",), "MATH": ("maths", "math", "mathematics"), "LAW": ("law",),
    "LAWS": ("law",), "BIOL": ("biology", "bio"), "CHEM": ("chemistry", "chem"), "PHYS": ("physics",),
    "PSYC": ("psychology", "psych"), "MGMT": ("management",), "BUSS": ("business",), "ENGL": ("english",),
    "HIST": ("history",), "ENGG": ("engineering",), "DATA": ("data science",),
}
_CODE = re.compile(r"\b([A-Z]{3,4})(\d{4})\b")


def learn(texts: Iterable[str]) -> dict[str, list[str]]:
    """{subject word: [unit codes the notes hold for it]}."""
    out: dict[str, set[str]] = {}
    for text in texts:
        for letters, digits in _CODE.findall(text or ""):
            for word in _SUBJECTS.get(letters, ()):
                out.setdefault(word, set()).add(letters + digits)
    return {word: sorted(codes) for word, codes in out.items()}


def named(text: str, units: dict[str, list[str]]) -> tuple[str, list[str]]:
    """The subject word `text` names and its codes, the longest word first; ("", []) when none."""
    low = " ".join(str(text or "").lower().split())
    for word in sorted(units, key=len, reverse=True):
        if re.search(rf"\b{re.escape(word)}\b", low):
            return word, units[word]
    return "", []


def expand(question: str, units: dict[str, list[str]]) -> str:
    """`question` with the codes of the subject it names added, for search:
    "study for accounting" -> "study for accounting ACC2100"."""
    _, codes = named(question, units)
    extra = [c for c in codes if c.lower() not in question.lower()]
    return f"{question} {' '.join(extra)}" if extra else question
