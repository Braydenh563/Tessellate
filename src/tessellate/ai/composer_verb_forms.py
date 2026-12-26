"""A verb's forms: "walks" as "walk", "keep" as "kept", and whether a word is a verb at all. Read by the rewording and by what was told."""

from __future__ import annotations

import functools
import re

PRONOUN = frozenset("i you we they he she it who".split())
NOT_VERBS = frozenset("the a an and or but so to of in on at for with from by my your his her our their this that these those it's as if when while because than there here very too home today every each some any no all both".split())


@functools.lru_cache(maxsize=1)
def irregular() -> dict[str, str]:
    from tessellate.ai import factgraph

    out = {lemma: pasts.split()[0] for lemma, pasts, _p in factgraph._IRREGULAR if lemma != "be"}  # noqa: SLF001
    return {**out, "read": "read", "put": "put", "let": "let", "set": "set", "cost": "cost", "hurt": "hurt", "hit": "hit", "shut": "shut", "sleep": "slept", "swim": "swam", "sing": "sang", "sit": "sat", "stand": "stood", "teach": "taught", "wake": "woke",
            "wear": "wore", "win": "won", "sell": "sold", "ride": "rode", "ring": "rang", "steal": "stole", "throw": "threw", "hide": "hid", "lend": "lent", "keep": "kept", "hear": "heard", "hold": "held", "understand": "understood", "leave": "left", "lie": "lay", "shine": "shone", "spend": "spent"}


def past_of(verb: str) -> str:
    low = verb.lower()
    if low in irregular():
        return irregular()[low]
    if low.endswith("e"):
        return f"{low}d"
    if re.search(r"[^aeiou]y$", low):
        return f"{low[:-1]}ied"
    if re.fullmatch(r"[^aeiou]*[aeiou][bdglmnprt]", low):
        return f"{low}{low[-1]}ed"
    return f"{low}ed"


def base_of(word: str) -> str:
    """"walks" as "walk", "goes" as "go", when the word is a verb that way."""
    low = word.lower()
    tried = [low, low[:-1] if low.endswith("s") and not low.endswith("ss") else "", low[:-2] if low.endswith("es") else "", f"{low[:-3]}y" if low.endswith("ies") else ""]
    return next((t for t in tried if t and is_verb(t)), "")


@functools.lru_cache(maxsize=2048)
def is_verb(word: str) -> bool:
    from tessellate.ai import composer_reference as reference

    if word in NOT_VERBS or word in PRONOUN:
        return False
    if word in irregular():
        return True
    rows = reference.senses(word)[1] if reference._words().get(word) else []  # noqa: SLF001
    return any(row[0].startswith("v") for row in rows)


def verb_first(word: str) -> bool:
    from tessellate.ai import composer_reference as reference

    rows = reference._words().get(word) or []  # noqa: SLF001
    return word in irregular() or bool(rows) and rows[0][0].startswith("v")
