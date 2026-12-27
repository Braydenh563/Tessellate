"""Words typed the quick way, spelled as the readers of plain English look for them: "i told lena id send it tmrw" is "I told
Lena I'd send it tomorrow".

Read by what a message tells (`ai/told_done.py`, `ai/told_undone.py`, `ai/told_off.py`) and by the promises a note makes
(`ai/promises_read.py`). Only the reading changes: what was typed is what is quoted, kept and looked for."""

from __future__ import annotations

import re

from tessellate.ai import promises_deeds

_NOT = "do|does|did|is|are|was|were|have|has|had|would|could|should|must|need"
_SMALL_NOT = re.compile(rf"\b({_NOT})nt\b", re.I)
_WHOLE = {"cant": "can't", "wont": "won't", "im": "I'm", "ive": "I've", "thats": "that's", "theres": "there's", "hes": "he's", "shes": "she's", "theyre": "they're", "theyve": "they've", "youre": "you're",
          "youve": "you've", "weve": "we've", "theyll": "they'll", "youll": "you'll", "whats": "what's", "whos": "who's", "tmrw": "tomorrow", "tmr": "tomorrow", "tmw": "tomorrow", "tomoz": "tomorrow",
          "2moro": "tomorrow", "2morrow": "tomorrow", "tomorrows": "tomorrow's", "todays": "today's", "tonights": "tonight's", "ppl": "people", "mins": "minutes"}
_WORDS = re.compile(rf"\b(?:{'|'.join(_WHOLE)})\b", re.I)
_I = re.compile(r"(?<![\w.'’@/])i(?=(?:['’](?:m|d|ll|ve))?(?:[\s,!?;:)]|\.(?!\w)|$))")
#: "I told her id send it", "ill call": each is a word of its own too ("my id", "he is ill"), so a doing must follow it.
_WILL = re.compile(r"(?<!['’\w])(?:(?P<d>id)|(?P<ll>ill)) (?P<next>(?:(?:also|just|then|never|definitely|probably|try to) )?(?P<verb>[a-z]+))\b", re.I)
_BEFORE_NOUN = re.compile(r"\b(?:my|your|his|their|our|the|an?|photo|user|new|is|are|was|were|am|be|been|feel|feels|feeling|felt|got|get|very|so|too|really|still|fell|no|this|that|of)\s+$", re.I)
_DOINGS = frozenset("be have go come see help pick need like love water feed clean finish start make take run walk try find move show lend cover babysit".split())
_N = re.compile(r"(?<=[^\W\d_]) n (?=[^\W\d_]['’\w])", re.I)
#: The one place in a sentence only a person can be: whoever something was told to, is owed or waited for.
_PERSON = re.compile(r"\b(?:told|promised|assured|owe) (?P<a>[a-z]{2,})(?= (?:(?:that )?I(?:['’]d|['’]ll| would| will)|an? |the |my |\d))|\bwaiting (?:on|for) (?P<b>[a-z]{2,})(?= (?:for|to)\b)|^(?P<c>[a-z]{2,})(?= (?:owes|still owes|promised) )")


_PRONOUNS = frozenset("me you him her it us them myself yourself himself herself themselves".split())


def spelled(text: str) -> str:
    """`text` with the shorthand of quick typing spelled out."""
    text = _WORDS.sub(lambda m: _as(m[0], _WHOLE[m[0].casefold()]), _SMALL_NOT.sub(r"\1n't", text))
    return _N.sub(" and ", _WILL.sub(lambda m: _will(m, text), _I.sub("I", text)))


def _as(typed: str, whole: str) -> str:
    return whole[:1].upper() + whole[1:] if typed[:1].isupper() else whole


def _will(m: re.Match, text: str) -> str:
    verb = m["verb"].casefold()
    if _BEFORE_NOUN.search(text[: m.start()]) or not (promises_deeds.is_known(verb) or verb in _DOINGS):
        return m[0]
    return f"I'{'d' if m['d'] else 'll'} {m['next']}"


def named(text: str, ordinary) -> str:  # noqa: ANN001
    """`text`, already `spelled`, with somebody's name that was typed small read as one where only a person can stand:
    "told lena I'd". A word `ordinary` knows ("told everyone I'd") is no name."""

    def up(m: re.Match) -> str:
        who = m.group(m.lastgroup)
        return m[0] if who in _PRONOUNS or ordinary(who) else m[0].replace(who, who.capitalize(), 1) if m.lastgroup == "c" else m[0][: -len(who)] + who.capitalize()

    return _PERSON.sub(up, text)
