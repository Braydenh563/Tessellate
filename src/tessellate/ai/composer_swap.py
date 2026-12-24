"""A follow-on question asked again of something else ("and kyoto?" after "how
much is the budget"), said as text; `composer_dialogue._swap_reading` wraps it
as the turn's `FollowOn`. Split out of composer_dialogue (its size cap, L624).
No model; the same with one on."""

from __future__ import annotations

import re


def in_shape(previous: str, other: str, subject: str, entity: bool) -> str:
    """The previous question with its subject swapped for `other`, when the
    question has a shape of its own."""
    start = previous.lower().find(subject.lower())
    before = previous[:start]
    if re.search(r"\b(the|my|a|an)\s+$", before, re.I):
        #: "and kyoto?" after "how much is the budget" is "how much is kyoto", not "the kyoto".
        bare = " " not in other.strip() and not entity
        other = re.sub(r"^(the|my|a|an)\s+", "", other, flags=re.I)
        before = re.sub(r"\b(?:the|a|an)\s+$", "", before, flags=re.I) if bare else before
    return before + other + previous[start + len(subject):]


def plain_what(previous: str, other: str, subject: str, entity: bool) -> str:
    """The previous plain "what" asked of `other` instead."""
    #: A plain "what" asked again of something else ("what did I do
    #: at the gym", then "what about running?"): the subject's phrase
    #: (its preposition and article too) gives way to the new one.
    start = previous.lower().find(subject.lower())
    lead_in = re.search(r"(?:\b(?:at|in|on|for|about|with|of|to)\s+)?(?:\b(?:the|my|a|an)\s+)?$", previous[:start], re.I)
    head = previous[: lead_in.start() if lead_in else start].rstrip()
    tail = previous[start + len(subject):]
    if re.search(r"\b(?:is|are|was|were|'s)$", head, re.I):
        #: "What is the launch plan?" then "what about the boiler?":
        #: not "what is the boiler", which asks something else.
        return f"What do my notes say about {other}?"
    bare_other = re.sub(r"^(the|my|a|an)\s+", "", other, flags=re.I)
    #: "What do my notes say about running?" asks about Lisbon too, never "say with Lisbon".
    about = re.match(r"about\b", lead_in.group(0) if lead_in else "", re.I)
    joined = f"with {other}" if entity and not about else f"about {bare_other}"
    return f"{head} {joined}{tail}"
