"""Bare comparatives after a list, read against the notes it named (L-chat-622).

"which came first" after "what did I do this week" was answered as a question
about the world. A ranking word with nothing to rank leans on the answer
before: the notes it named are the sides, the ends of the list since a list
runs by day.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from tessellate.ai.common_words import WORDS
from tessellate.core.lazyre import lazy_compile

#: "which came first", "which one was the oldest", "and which is newest".
_FIRST = lazy_compile(
    r"^(?:and |so )?which (?:one |note )?(?:came|was|is|did i write) (?:the )?(first|last|earliest|oldest|newest|latest|most recent)\W*$", re.I
)
_LINKED = lazy_compile(r"\[\*\*([^*\]\n]+)\*\*\]\(#/notes/")
_OLDER = frozenset({"first", "earliest", "oldest"})


def follow_first(text: str, said: str, named: Callable[[str], list[str]]) -> str | None:
    """"which came first" after a list of notes: the older of its two ends, asked again."""
    found = _FIRST.match(" ".join(text.split()))
    #: The linked names first: a week listing's bold day labels ("**Yesterday:**") are no notes.
    names = (_LINKED.findall(said) or [n for n in named(said) if not n.endswith(":")]) if found else []
    if len(names) < 2:
        return None
    word = "older" if found.group(1).lower() in _OLDER else "newer"
    return f"which is {word}, “{names[0]}” or “{names[-1]}”"


_LISTED = lazy_compile(r"^- \[?([^\]\n]+?)\]?(?:\([^)\n]*\))?, [^,\n]+$", re.M)


def one_listed(answer: str) -> list[str]:
    """The one note a tag or kind listing named, when it named only one."""
    found = _LISTED.findall(answer)
    return found if len(found) == 1 else []


#: A name in an answer's sentence: a capitalised word not at the sentence's start, less the calendar's own.
_NAME = lazy_compile(r"(?<=\s)([A-Z][\w&'-]+(?:\s[A-Z][\w&'-]+)*)")
_CALENDAR = frozenset(
    "January February March April May June July August September October November December "
    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday I".split()
)


#: A word that stands for the thing before it ("Her birthday is 4 June") is no thing of its own.
_STANDS_FOR = frozenset("he she they it his her hers their theirs its him them this that these those".split())


def items_said(answer: str) -> list[str]:
    """The names an answer that linked no note said, one per sentence, in its order: "the second one"
    after "You applied to PwC ... Also: You applied to Deloitte ..." is Deloitte (L-chat-738)."""
    text = re.sub(r"\*\*[^*\n]+:\*\*", " ", answer or "")
    names = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        found = [n for n in _NAME.findall(" " + sentence.strip()) if n.removesuffix("s") not in _CALENDAR and n.lower() not in WORDS and n.lower() not in _STANDS_FOR]
        #: "Priya" after "Priya Shah" is her again, not a second thing (L-chat-8503).
        if found and not any(set(found[0].split()) <= set(n.split()) for n in names) and not sentence.strip().lower().startswith(("from ", "your ")):
            names.append(found[0])
    return names if len(names) >= 2 else []


def app_verb(text: str) -> bool:
    """"merge them" after a comparison is the app's own verb, said to the wrong place, never a follow-on to search."""
    from tessellate.ai import act_registry

    #: "split that between 2" is the calculator's, not the app's Split (test_composer_figures_1110).
    return bool(act_registry.app_verb(text)) and not re.search(r"\d", text)


#: "Order them by words" after a list: "them" is the kind the list was of, so it is asked again as
#: "order my documents by words" (L-chat-708).
_ORDER_THEM = lazy_compile(
    r"^(?:(?:ok(?:ay)?|and|so|now|can you|could you|please)[, ]+)*(?P<verb>sort|order|rank|arrange)\s+(?:them|these|those)\s+(?P<rest>(?:by|on|in)\b.+)$", re.I
)
_LISTED_KIND = lazy_compile(r"\b(documents|notes)\b", re.I)
#: "My notes about running": "them" is those notes, not every note; `composer_working_set` sorts the lines shown.
_KIND_NARROWED = lazy_compile(r"\bnotes (?:about|on|with|mentioning|tagged|for|from)\b", re.I)


def order_them(text: str, previous: str) -> str | None:
    """The question "order them by words" means after `previous` listed documents or notes, else None."""
    got = _ORDER_THEM.match((text or "").strip().rstrip(" ?.!"))
    kinds = _LISTED_KIND.findall(previous or "") if got and not _KIND_NARROWED.search(previous or "") else []
    return f"{got.group('verb').lower()} my {kinds[-1].lower()} {got.group('rest')}" if kinds else None
