"""One symbol asked about, answered from its Unicode name: "∋ - what is this symbol?", "what does ¶ mean".

The names come with Python (`unicodedata`), so no list is kept here and no note is read. Only a character that is
not a letter or digit of ordinary writing is a symbol: "what is a" stays a question for the notes.
"""

from __future__ import annotations

import re
import unicodedata

from tessellate.ai.composer_clock import computed
from tessellate.ai.composer_study import Ctx, Reply

_KIND = r"(?:symbol|character|char|sign|emoji|icon|glyph|mark|letter|operator|punctuation)"
_WHAT = r"(?:what(?:'s|s| is| does| do)|whats|what kind of|which)"
#: The symbol first ("∋ - what is this symbol?"), or inside the question ("what does ∋ mean", "name of the ∋ symbol").
_ASKS = (
    re.compile(rf"^(?P<c>\S{{1,8}})\s*[-:,;?=]*\s*(?:{_WHAT}\s+)?(?:(?:this|that|it|the)\s*)?(?:{_KIND}\s*)?(?:called|mean|name|means|is this|is that|is it)?$", re.I),
    re.compile(rf"^(?:{_WHAT}|(?:what's |what is )?the name (?:of|for)|name|identify|explain|define|tell me about)\s+(?:(?:this|that|the|a|an)\s+)?(?:{_KIND}\s*:?\s+)?(?P<c>\S{{1,8}})(?:\s+{_KIND})?(?:\s+(?:called|mean|means|stand for|for|named))?$", re.I),
)
_SORT = {
    "Sm": "a mathematical symbol", "Sc": "a currency symbol", "So": "a symbol", "Sk": "a modifier symbol", "Lm": "a modifier letter",
    "P": "a punctuation mark", "L": "a letter", "N": "a number", "M": "a combining mark",
}


def _symbol(said: str) -> str:
    """The one symbol in `said` without its joiners and selectors, or ""."""
    kept = [c for c in said.strip("\"'“”‘’`") if unicodedata.category(c) not in ("Cf", "Mn", "Cc") or c == "\u0301"]
    if len(kept) != 1:
        return ""
    char = kept[0]
    #: A letter of plain writing ("a", "é") is a word here; a Greek or other letter is a sign people ask about.
    plain = char.isalnum() and ord(char) < 0x250
    return "" if plain or not unicodedata.name(char, "") else char


def answer(ctx: Ctx) -> Reply | None:
    said = " ".join((ctx.question or "").split()).rstrip(" ?.!") if len(ctx.question or "") <= 80 else ""
    whole = " ".join((ctx.question or "").split())
    if not said or not re.search(r"[a-z]{3}", said, re.I):
        return None
    for text in dict.fromkeys((said, whole.rstrip("?"))):  # "what does ! mean" keeps its mark
        for asks in _ASKS:
            if (found := asks.match(text.strip())) and (char := _symbol(found["c"])):
                #: "- what is this" is a list row or a quote being asked about, not a question about the dash.
                if found.start("c") == 0 and char in "-*\u2022>#\u2013\u2014" and not re.search(rf"\b{_KIND}\b", text, re.I):
                    continue
                sort = unicodedata.category(char)
                name = unicodedata.name(char).lower()
                return computed(f"{char} is the “{name}” character, {_SORT.get(sort) or _SORT.get(sort[0], 'a character')}.", f"the Unicode name of U+{ord(char):04X}")
    return None
