"""Bare comparatives after a list, read against the notes it named (L-chat-622).

"which came first" after "what did I do this week" was answered as a question
about the world. A ranking word with nothing to rank leans on the answer
before: the notes it named are the sides, the ends of the list since a list
runs by day.
"""

from __future__ import annotations

import re
from collections.abc import Callable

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


def app_verb(text: str) -> bool:
    """"merge them" after a comparison is the app's own verb, said to the wrong place, never a follow-on to search."""
    from tessellate.ai import act_registry

    #: "split that between 2" is the calculator's, not the app's Split (test_composer_figures_1110).
    return bool(act_registry.app_verb(text)) and not re.search(r"\d", text)


def no_follow(text: str) -> bool:
    """A turn that is no follow-on to read: the app's own verb, or a sign-off ("got it", "no thanks", "hold on") that the
    follow readers would take for a correction or a "that" (L-chat-739). "yes" stays: it answers an offer."""
    from tessellate.ai import question_noise

    return app_verb(text) or (bool(question_noise.social_kind(text)) and not re.match(r"^(?:yes|yep|yeah|yup|sure|please|ok(?:ay)?)\b", text.strip(), re.I))
