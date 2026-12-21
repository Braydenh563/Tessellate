"""A shorthand sentence said back with its subject (L-chat-482, audit 1212 row 13).

A note written for oneself drops the "I": "Slept 5 hours, felt awful all
day.", "Changed my mind: we use Postgres". Said back as an answer it read as
a fragment with no one doing anything. A sentence that opens on what the
writer did is said as "You slept 5 hours and felt awful all day." One rule
for the digest (moved here from `composer_digest_sentences`, which missed
the irregular pasts "slept" and "felt"), the composer's quoted answers and
the period summaries (`composer_happened`). No model, so the same with one on
(decision 75), where these sentences are the model's context.
"""

from __future__ import annotations

import functools
import re

from tessellate.ai import factgraph
from tessellate.ai.composer_digest_words import FUNCTION_WORDS, _dictionary
from tessellate.core.lazyre import lazy_compile

#: Past forms the event lexicon lacks or shares with an order ("Hit the gym", "Rung mum", "Learnt to knit").
_PAST_EXTRA = frozenset({"hit", "had", "rung", "learnt"})
#: Past forms that also lead a noun ("Left knee", "Used car", "Found objects") are no doing.
_NOT_A_DOING = frozenset({"left", "used", "fed", "lit", "bent", "found", "based", "related", "limited", "need"})
#: "-ed" words that describe the writer rather than say what they did.
_FELT = frozenset("""
tired bored excited scared stressed worried interested pleased relieved annoyed surprised confused exhausted motivated
inspired determined frustrated disappointed amazed impressed satisfied overwhelmed embarrassed delighted thrilled shocked
married engaged injured hooked obsessed sorted done prepared organised organized sunburned sunburnt
""".split())
#: "Booked for 18 December at 10:30", "Moved to Thursday": the thing set for a day, not the writer's act (L-chat-474).
_SET_FOR = lazy_compile(r"^[a-z]+ed\s+(?:in\s+)?(?:for|to)\s+(?:the\s+|next\s+|this\s+)?(?:\d|(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|today\b|tomorrow\b|tonight\b|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b)", re.I)
#: "Rained all day, baked banana bread": the weather did the first (audit 1031 C13).
WEATHER_VERBS = frozenset("rained snowed poured drizzled hailed stormed thundered sleeted misted".split())
_FIRST = re.compile(r"\s*([A-Za-z]+)\b(?!:)")
_DESCRIBED = re.compile(r"\s*[A-Za-z]+,\s*([\w-]+)")
_JOINT = re.compile(r", ([a-z]+)\b")


@functools.cache
def _pasts() -> frozenset[str]:
    """Irregular and listed pasts that differ from their lemma ("slept", "changed"), so an
    order ("Read 20 books", "Set the alarm") is never one."""
    forms = {form for form, lemma in factgraph._past_forms().items() if form != lemma}  # noqa: SLF001
    return frozenset(forms | _PAST_EXTRA) - _NOT_A_DOING - _FELT


def did(word: str) -> bool:
    """What the writer did ("Baked", "Slept"): a known past, or an "-ed" dictionary word not a feeling."""
    low = word.lower()
    if low in _pasts():
        return True
    known = _dictionary()
    if not re.fullmatch(r"[a-z]{3,}ed", low) or low.endswith("eed") or low in _FELT or low in _NOT_A_DOING or not known:
        return False
    #: "baked", "repotted": the word or its stem ("bake", "repot") is English.
    return any(w in known for w in (low, low[:-1], low[:-2], low[:-3]))


#: "Accrued expenses are liabilities": a copula within the first words, with no comma before it, gives the
#: opening participle a noun to modify; it is a subject, not a diary line (L-chat-939).
_COPULA_EARLY = re.compile(r"^[^,;:.]+?\b(?:is|are|was|were)\b", re.I)


def subjectless(text: str) -> bool:
    """Whether `text` opens on what the writer did, with no subject ("Slept 5 hours")."""
    first = _FIRST.match(text or "")
    if first and len(text.split()) > 2 and _COPULA_EARLY.match(text) and text.split()[0].lower() not in ("was", "were", "is", "are"):
        return False
    if not first or not did(first.group(1)) or first.group(1).lower() in WEATHER_VERBS or _SET_FOR.match(text.lstrip()):
        return False
    #: "Refined, non-corny pickup lines" describes its subject, it is no act (L-chat-379).
    nx = _DESCRIBED.match(text)
    return not (nx and not did(nx.group(1)) and nx.group(1).lower() not in FUNCTION_WORDS)


_THIRD_LEAD = re.compile(r"(?:her|his|their|she|he|they|hers|him|them)\b", re.I)


def with_antecedent(text: str, title: str) -> str:
    """A sentence that opens on a third-person pronoun, quoted away from the sentence before it, with the
    note's title in front as who it is about ("Jess: Her birthday party is 19 December."); any other as written."""
    title = (title or "").strip(" :;,.")
    if not title or not _THIRD_LEAD.match(text.lstrip()):
        return text
    return f"{title}: {text}"


def as_you(text: str) -> str:
    """A note's own past-tense start said as "you ...": "Rung mum" is "you rang mum" (the participle is the
    British note-taker's short form, never the you-form)."""
    text = text.lstrip()
    return "you " + re.sub(r"^rung\b", "rang", text[:1].lower() + text[1:])


def give_subject(text: str) -> str:
    """"Slept 5 hours, felt awful all day" as "You slept 5 hours and felt
    awful all day"; any other sentence as written."""
    if not subjectless(text):
        return text
    said = as_you(text)
    #: Two doings spliced by a comma ("slept 5 hours, felt awful") are joined by "and", once.
    joints = [m for m in _JOINT.finditer(said) if did(m.group(1))]
    if len(joints) == 1:
        said = said[: joints[0].start()] + " and " + said[joints[0].start() + 2 :]
    return "Y" + said[1:]
