"""Filler and asides typed around a request, read past before anything reads it.

Two passes behind `question_noise.drop_filler`: the sounds typed while
thinking ("errrmmm. hi", INBOX 1485) and the asides at a request's ends
("erm, recent notes ig", L-chat-713: answered "No luck in your notes" with
"Search the web for ig"). `undoubled` reads a slang hello's doubled last
letter once ("what upp", L-chat-712). Kept apart from `question_noise`, which
is at its size cap; it reads that module's tables when called.
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: A whitespace-bounded run is one word; the shape check is on that run alone
#: (letters, then the punctuation typed after them), so no pattern scans a long
#: run twice (CodeQL 1890, 1894).
_WORD_RUN = lazy_compile(r"\S+")
_FILLER_SHAPE = lazy_compile(r"([A-Za-z]+)[.,;:!…]*")

#: Words typed around a request and no part of it: read past at either end,
#: never in the middle, where one is the sentence's own ("who said lol").
_ASIDE = r"(?:ig|idk|lol|lmao|tbh|ngl)"
_ANY_ASIDE = lazy_compile(rf"\b{_ASIDE}\b", re.I)
_ASIDE_LEAD = lazy_compile(rf"^(?:{_ASIDE}\b[\s,.;:!]*)+", re.I)
_ASIDE_TAIL = lazy_compile(rf"(?:[\s,.;:!]+{_ASIDE})+[\s.!]*$", re.I)
#: "ig" is also a place ("ig post ideas"): it leads as an aside only before a comma.
_IG_LEAD = lazy_compile(r"^ig\b(?!\s*,)", re.I)
#: After or before these an aside is the thing spoken of ("what does idk mean", "lol is a word").
_SAID_OF = frozenset("mean means meant say says said word called is are was".split())
_WORDS = lazy_compile(r"[^\W\d_]+")


class _Host:
    """`question_noise` (set by `bind`): it imports this module, so this one never imports it back (the cycle lint)."""

    module = None


def bind(module) -> None:  # noqa: ANN001
    _Host.module = module


def _without_filler(run: re.Match[str]) -> str:
    question_noise = _Host.module

    word = _FILLER_SHAPE.fullmatch(run.group(0))
    return "" if word and question_noise.is_filler(word.group(1)) else run.group(0)


def _spoken_dropped(text: str) -> str:
    """`text` without "umm" and "errm" and the punctuation typed after them."""
    if not re.search(r"(?i)\b(?:u|e|h|m|a)", text):
        return text
    kept = _WORD_RUN.sub(_without_filler, text)
    if kept == text:
        return text
    #: Spaces fold within a line; the line breaks stay (a numbered list after a
    #: colon is steps, and "make this a flowchart:\n1. ..." must keep them).
    lines = [" ".join(line.split()) for line in kept.split("\n")]
    kept = "\n".join(line for line in lines if line).lstrip(",.;: \n")
    return kept if re.search(r"\w", kept) else text


def _names_the_aside(rest: str, lead: re.Match[str] | None, tail: re.Match[str] | None) -> bool:
    """Whether the words left speak of the aside itself: "what is ig", "my
    ig", "delete ig" (a bare aside needs a request of two words before it),
    "lol is a word"."""
    question_noise = _Host.module

    words = _WORDS.findall(rest.lower())
    if not words or (lead and words[0] in _SAID_OF):
        return True
    bare_tail = bool(tail) and not re.match(r"\s*[,.;:!]", tail.group(0))
    return bare_tail and (len(words) < 2 or words[-1] in question_noise._OPEN_END or words[-1] in _SAID_OF)


def _asides_dropped(text: str) -> str:
    """`text` without the asides at its ends; as typed when they are all of it,
    the subject of it, or part of a turn of small talk ("lol ok")."""
    question_noise = _Host.module

    lead = None if _IG_LEAD.match(text) else _ASIDE_LEAD.match(text)
    rest = text[lead.end() :] if lead else text
    tail = _ASIDE_TAIL.search(rest)
    rest = (rest[: tail.start()] if tail else rest).strip(" ,;:")
    if rest == text or not rest or _names_the_aside(rest, lead, tail):
        return text
    return text if question_noise.social_kind(rest) else rest


def drop_filler(text: str) -> str:
    """Both passes; `question_noise.drop_filler` is the name callers use."""
    if not text:
        return text
    if _ANY_ASIDE.search(text):
        text = _asides_dropped(_spoken_dropped(text))
    return _spoken_dropped(text)


def undoubled(text: str) -> str:
    """`text` with a letter doubled at the end of a non-word read once when
    that makes a small-talk phrase ("what upp" is "what up"); a stretch of
    three is `question_noise.destretch`'s."""
    from tessellate.ai import spelling

    question_noise = _Host.module

    words = text.split()
    for i, word in enumerate(words):
        if len(word) > 2 and word[-1] == word[-2] and word not in question_noise.SOCIAL and not spelling.is_word(word):
            words[i] = word[:-1]
    read = " ".join(words)
    return read if read != text and any(phrase in read for phrase in question_noise.SOCIAL_PHRASES) else text
