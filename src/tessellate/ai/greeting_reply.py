"""What the model is handed for a dashboard greeting, and what it may hand back
(L-chat-955, with the voice sheet of L-chat-954 and L-chat-1106).

The model gets the notebook's one true fact and the persona's voice sheet
(`greeting_sheet`), so it has something to say and a voice to say it in. Its
reply stands only if it passes the same three checks the composed line is
built to: no question, under 14 words, and it names the fact when there is
one. Anything else is the composed hello and the fact beside it
(`api/routes_insights.py`).
"""

from __future__ import annotations

import re

from tessellate.ai import greeting_sheet

MAX_WORDS = 13
_WORD = re.compile(r"[a-z']{4,}")
#: Words that are in a fact only to be grammatical.
_PLAIN = frozenset("that this with from have been your today were what when there their".split())


def sheet_for(names) -> greeting_sheet.Sheet | None:  # noqa: ANN001  # a voice's names
    return next((greeting_sheet.SHEETS[n] for n in names if n in greeting_sheet.SHEETS), None)


def brief(fact_text: str, names=()) -> str:  # noqa: ANN001
    """The sentences added to the system prompt: the fact, then the voice."""
    out = ""
    if fact_text:
        out += f" Say this true fact from their notebook in your own words, in the same sentence as the hello: {fact_text}"
    else:
        out += " There is nothing in particular to report, so just say a plain hello."
    sheet = sheet_for(names)
    if sheet:
        out += f" Your voice is {', '.join(sheet.traits)}. Never use: {'; '.join(label for label, _ in sheet.banned)}."
        out += " Lines in this voice: " + " ".join(sheet.examples[:4])
    return out


def names_the_fact(phrase: str, fact_text: str) -> bool:
    """Whether the greeting shares a content word of the fact (a title, a day, a count word)."""
    key = {w for w in _WORD.findall(fact_text.lower()) if w not in _PLAIN}
    return not key or bool(key & set(_WORD.findall(phrase.lower())))


def acceptable(phrase: str, mark: str, fact_text: str = "") -> bool:
    """No question, under 14 words, and the fact named when there is one."""
    return mark != "?" and len(phrase.split()) <= MAX_WORDS and names_the_fact(phrase, fact_text)
