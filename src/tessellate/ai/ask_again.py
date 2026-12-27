"""Which questions are worth offering again, and when two of them are one (L-general-12852).

The Ask page offered back whatever was typed there, so "yeah" and "what up" stood among the questions with "why" and "and
tomorrow", which ask nothing without the turn before them. What is small talk, what names a subject and what the subject is are
all read by the readers that already decide it for an answer (`intent`, `general_ask`), never by a list kept here.
"""

from __future__ import annotations

import re

from tessellate.ai import act_registry, general_ask, intent, meaning, when
from tessellate.ai.note_recency import is_recency_ask
from tessellate.core import clock

#: "and tomorrow", "what about friday": a day on its own is the turn before it, asked of another day.
_LEAD = re.compile(r"^\W*(?:(?:and|but|or|so|ok|okay|also|then)\b\W*)*(?:(?:what|how) about\b\W*)?(?:(?:on|for|in)\b\W*)*", re.I)
#: What is asked of a subject, where that is a different question: what is due on it, and the whole of it said short.
_ASKED_OF = (
    ("due", re.compile(r"\b(?:need to|have to|got to|must|should i|to[- ]?do|due|outstanding)\b", re.I)),
    ("summary", re.compile(r"\b(?:summari[sz]e|summary|sum up)\b", re.I)),
)
#: How it was asked, which is no part of what about.
_ASKING = frozenset(meaning.stem(w) for w in "save saved latest need due outstanding".split())
#: "Where did I put the key", "where did I leave it": where it is, in the words for how it got there.
_PUT = frozenset(meaning.stem(w) for w in "put leave left keep kept store stored".split())
#: What of the subject: "who has the key" and "where is the key" are two questions.
_WHICH = re.compile(r"\b(who|whose|when|why|how|where)\b", re.I)


def _writes(question: str) -> bool:
    """An act that was done when it was said: offered again it would be done twice."""
    act = act_registry.typed_reader(question, clock.wall())
    known = act_registry.ACTS.get(act["intent"]) if act else None
    return known is not None and known.writes


def _is_a_day(words: str) -> bool:
    """A day and nothing else: "friday", "next week", "3 November", and "january", which is read as "in january"."""
    for said in (words, f"in {words}"):
        found = when.find(said)
        if found and not said.replace(found[0][2], "").strip(" ,"):
            return True
    return False


def worth_asking_again(question: str) -> bool:
    """Whether this is a question about something, that means the same with no turn before it."""
    asks = intent.classify(question)
    if asks in (intent.SMALLTALK, intent.ABOUT_APP) or asks == intent.ACT and _writes(question):
        return False
    rest = _LEAD.sub("", question).strip(" ?.!")
    if not rest or rest != question.strip(" ?.!") and _is_a_day(rest):
        return False
    return bool(meaning_of(question)) or general_ask.is_personal(question) or is_recency_ask(question)


def meaning_of(question: str) -> frozenset[str]:
    """What a question asks, for telling two wordings of one: "jokes" and "What have I saved about jokes?" are the same.
    Empty for one that names nothing ("Summarise my notes"), which is compared as it is written."""
    about = frozenset(general_ask.subject_stems(question)) - _ASKING
    if re.search(r"\bwhere\b", question, re.I):
        about -= _PUT
    return about.union(name for name, asked in _ASKED_OF if asked.search(question)) if about else about


def same_ask(question: str) -> tuple[frozenset[str], str] | None:
    """What makes two of the person's own questions one: about the same, and asking the same of it. None for one that
    names nothing, which is only itself."""
    about, which = meaning_of(question), _WHICH.search(question)
    return (about, which[1].lower() if which else "") if about else None
