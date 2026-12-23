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
from tessellate.core.calendar_words import MONTH_ALT_LOWER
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
#: What the word after a past says it is. "Baked bread" has its object, so the writer did it; "Built by hand",
#: "Closed on Mondays" and "Serviced 4 October by Dave" do not: something was built, closed or serviced, and only
#: a verb that needs no object is the writer's there ("Walked by the river", "Worked on the talk"). Unsure, the
#: note keeps its own words (audit 1222). A currency sign is stepped over: "Spent $84" has its amount as its object.
_BY_NEXT = lazy_compile(r"[A-Za-z]+(?: (?:again|twice|already|finally|entirely|mostly|partly|just|also|only|[a-z]+ly))*(?: (?P<by>by)\b|(?P<none>\s*(?:[,;.!?(]|$))|\s+(?:[$£€¥]\s?)?(?P<next>[\w'’]+)(?:\s+(?P<then>[\w'’]+))?)", re.I)
_LINKS = frozenset("""
about above across after against along among around as at because before behind below beneath beside between beyond but
during except for from in inside into like near of off on onto opposite outside over past per since than through throughout
till to toward towards under until up upon via when where while with within without and or then so until
last next this every each today yesterday tomorrow tonight here there again now earlier later early late weekly daily monthly
""".split())
#: "This" and "last" start a time ("fixed last week") or an object ("read this book", "ate last night's pizza").
_TIME_AFTER = frozenset("week weekend month year night morning afternoon evening spring summer autumn winter fall time day hour".split())
_EITHER = frozenset({"last", "next", "this", "every", "each"})
#: Small words that part from their verb and leave its object ("picked up the parcel", "put off the call").
_PARTICLES = frozenset("up down off out over on in back away around along through".split())
#: Verbs with nobody else to do them to: what follows never makes the writer the thing done.
_MOVED = frozenset("""
walked jogged cycled biked hiked travelled traveled wandered strolled commuted popped nipped dropped stopped passed
arrived landed returned headed stayed lived waited relaxed rested napped dozed worked talked chatted looked listened
cried laughed smiled played practised practiced trained exercised skied skated surfed danced studied shopped browsed
camped fished finished started ended tried learned learnt worried wondered agreed argued complained apologised apologized
volunteered celebrated gamed coded experimented voted prayed meditated journaled journalled reflected focused focussed
concentrated struggled procrastinated failed competed raced climbed rowed stretched sweated coughed sneezed dined snacked
jumped rose swam sat stood slept fell felt thought heard spent got had met meant knew understood fought won sang
partied dreamed dreamt sailed skipped replied responded reacted sulked rung hit struggled leaned logged
""".split())
#: Verbs the writer does with no object, though they can be done to a thing ("Paid at the desk", never "Paid by card").
_OPEN = frozenset("""
paid handed cooked helped called checked signed registered enrolled joined applied parked searched asked phoned texted emailed messaged
visited told read wrote moved changed turned decided settled voted managed prepared planned picked drove lost learned
""".split()) | _MOVED
#: Past and order spelled alike ("Cut back the lavender"): done only when the sentence tells of a day gone by or of another doing.
_ALIKE = frozenset({"cut", "let", "put", "quit", "read", "set", "shut"})
_GONE_BY = lazy_compile(r"\b(?:yesterday|today|earlier|ago|this morning|last (?:night|week|month|year|weekend))\b", re.I)
#: "Fried rice", "Smoked paprika": how the food is, before it is what the writer did.
_KEPT_FOOD = frozenset("fried dried smoked mashed grated tinned canned pickled roasted salted minced".split())
_DETERMINERS = frozenset("a an the my your our his her their its some all both two three four five me him them us it another".split())
_FIRST = lazy_compile(r"\s*([A-Za-z]+)\b(?!:)")
_DESCRIBED = lazy_compile(r"\s*[A-Za-z]+,\s*([\w-]+)")
_JOINT = lazy_compile(r", ([a-z]+)\b")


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


_DAY_WORD = lazy_compile(
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?$|(?:" + MONTH_ALT_LOWER
    + r"|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)$", re.I)


@functools.cache
def _irregular_participles() -> frozenset[str]:
    return frozenset(w for _lemma, _past, form in factgraph._IRREGULAR for w in form.split())  # noqa: SLF001


def _done_to(low: str) -> bool:
    """A past that is also what was done to something ("built", "taught", "serviced"), unlike "wrote" or "went"."""
    return low.endswith("ed") or low in _irregular_participles()


def _time_or_place(m: re.Match) -> bool:
    """Whether the word after the past starts a time or a place, not the verb's object."""
    after, then = m["next"].lower(), (m["then"] or "").lower()
    if after in _EITHER:
        return then in _TIME_AFTER or bool(_DAY_WORD.match(then))
    if after in _PARTICLES:
        #: "Sent off the parcel" has its object after the small word; "Kept in the shed" does not.
        return after in ("in", "on", "over", "through", "along", "around") or not then or then in _LINKS or bool(_DAY_WORD.match(then))
    return after in _LINKS or bool(_DAY_WORD.match(after)) or (after[:1].isdigit() and bool(_DAY_WORD.match(then)))


def _object_after(low: str, m: re.Match) -> bool:
    """Whether what follows the past `low` lets it be the writer's act (see `_BY_NEXT`)."""
    if not _done_to(low):
        return True
    if m["by"]:
        return low in _MOVED
    if m["next"] is None:
        return low in _OPEN
    if low in _KEPT_FOOD:
        return m["next"].lower() in _DETERMINERS
    return low in _OPEN or not _time_or_place(m)


def acted(text: str) -> bool:
    """Whether the past `text` opens on is the writer's own act, sure enough to say "you" before it."""
    m = _BY_NEXT.match(text.lstrip())
    first = _FIRST.match(text)
    if not m or not first:
        return False
    low = first.group(1).lower()
    #: "Cleaned, cooked and slept": another doing that can only be the writer's says who did this one too.
    joined = any(did(w) and (w in _OPEN or not _done_to(w)) for w in re.findall(r"(?:,|;|\band|\bthen) ([a-z]+)\b", text))
    if low in _ALIKE:
        return joined or bool(_GONE_BY.search(text))
    if low in _NOT_A_DOING:
        return (m["next"] or "").lower() in _DETERMINERS
    return (joined and not m["by"]) or _object_after(low, m)


#: "Accrued expenses are liabilities": a copula within the first words, with no comma before it, gives the
#: opening participle a noun to modify; it is a subject, not a diary line (L-chat-939).
_COPULA_EARLY = lazy_compile(r"^[^,;:.]+?\b(?:is|are|was|were)\b", re.I)


def subjectless(text: str) -> bool:
    """Whether `text` opens on what the writer did, with no subject ("Slept 5 hours")."""
    first = _FIRST.match(text or "")
    if first and len(text.split()) > 2 and _COPULA_EARLY.match(text) and text.split()[0].lower() not in ("was", "were", "is", "are"):
        return False
    if not first or not did(first.group(1)) or first.group(1).lower() in WEATHER_VERBS or _SET_FOR.match(text.lstrip()):
        return False
    if not acted(text):
        return False
    #: "Refined, non-corny pickup lines" describes its subject, it is no act (L-chat-379).
    nx = _DESCRIBED.match(text)
    return not (nx and not did(nx.group(1)) and nx.group(1).lower() not in FUNCTION_WORDS)


_THIRD_LEAD = lazy_compile(r"(?:her|his|their|she|he|they|hers|him|them)\b", re.I)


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
