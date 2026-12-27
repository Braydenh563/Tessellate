"""What, who or when a note's own label says: "Contractor: Delgado & Sons", "Deadline: 30 June", "Serves 4".

"Who is the kitchen contractor" was answered with the first name the note held, "who owns Orion" with whoever
"will own" a part of it, "how many does the soup serve" with the roasting: the line that answers states its value
beside the very word asked. Here the question is read into the label it asks for and the thing it is about; a
note about the thing (its title, tags or words hold the rest of the question) with that label, that role in
brackets after a name, or that verb beside a figure, gives the answer, quoted.

None when no note labels it, or two notes give different values: the turn goes on to the readers as before.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from difflib import get_close_matches

from sqlalchemy.orm import Session

from tessellate.core import first_line
from tessellate.core.config import days_from_today
from tessellate.ai import ask_claim, ask_focus, recognise
from tessellate.core.request_words import ASK_LEAD

_WHO_ON = re.compile(rf"{ASK_LEAD}who(?:['’]s| is| are| was| were)\s+(?:working\s+|involved\s+)?(?:on|in)\s+(?P<rest>.+?)[?.!\s]*$", re.I)
_WHO_IS = re.compile(rf"{ASK_LEAD}who(?:['’]s| is| are| was| were)\s+(?P<rest>(?:the|my|our)\s+.+?)[?.!\s]*$", re.I)
_WHO_DOES = re.compile(rf"{ASK_LEAD}who\s+(?P<verb>(?!is\b|was\b|does\b|has\b)[a-z]{{3,}}s)\s+(?P<rest>(?!to\b|me\b).+?)[?.!\s]*$", re.I)
#: "When is the Orion deadline", "what's the deadline for Orion": a "Deadline:" line in the note about Orion says.
_WHEN = re.compile(rf"{ASK_LEAD}(?:when|what)(?:['’]s| is| was)\s+(?P<rest>(?:(?:the|my|our)\s+)?(?:\S.*?\s)?(?:deadline|due date)(?:\s+(?:for|of|on)\s+.+?)?)[?.!\s]*$", re.I)
#: "What's the Orchard budget": a "Budget:" line, or "Budget is 4,500 pounds". "What's in my budget" asks for its lines.
_WHAT_SUM = re.compile(rf"{ASK_LEAD}what(?:['’]s| is| was)\s+(?P<rest>(?!in\b|on\b)(?:(?:the|my|our)\s+)?(?:\S.*?\s)?budget(?:\s+(?:for|of|on)\s+.+?)?)[?.!\s]*$", re.I)
_HOW_MANY = re.compile(rf"{ASK_LEAD}how many\s+(?:(?:people|guests)\s+)?(?:does|do|did|can|will)\s+(?P<rest>.+?)\s+(?P<verb>[a-z]{{3,}})[?.!\s]*$", re.I)
#: The labels a group's people sit under, for "who is on the panel" and "who is working on Harbor".
_GROUP = frozenset("team panel crew staff people member members attendee attendees present committee cast".split())
_LABEL = re.compile(r"(?:^|(?<=[.!?]\s))[-*\s]*(?:\*\*)?(?P<label>[A-Z][\w &/'’-]{0,40}?)(?:\*\*)?:(?:\*\*)?\s+(?P<value>\S.*?)(?=(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<!\bMrs)(?<!\bProf)(?<!\bSt)[.!?](?:\s|$)|$)", re.M)
#: The same said as a sentence ("Budget is 4,500 pounds"), read only for a day or a sum, which the value has to hold.
_IS = re.compile(r"(?:^|(?<=[.!?]\s))[-*\s]*(?P<label>(?:(?:The|Our|My)\s)?[A-Z\w][\w &/'’-]{0,40}?)\s(?:is|was)\s(?P<value>\S.*?)(?=[.!?](?:\s|$)|$)", re.M)
_KINDS = {"when": ("date", "datetime"), "sum": ("money", "number")}
#: "Harbor: ask for the deadline to move" is a note on Harbor, and gives no deadline.
_SAYS = {"when": re.compile(r"\b(?:deadline|due)\b", re.I), "sum": re.compile(r"\bbudget\b", re.I)}
_ROLE = re.compile(r"(?P<name>[A-Z][\w'’-]+(?:\s[A-Z][\w'’-]+){0,2})\s\((?P<role>[^()\n]{2,40})\)")
#: Who a value opens with: a person or a firm ("Delgado & Sons", "Dr. Imani Hughes").
_NAMED = re.compile(r"^(?:(?:Dr|Mr|Mrs|Ms|Prof)\.?\s)?[A-Z][\w'’-]*(?:\s(?:(?:&|and|de|van|von)\s)?[A-Z][\w'’-]*)*")


@dataclass(frozen=True)
class Asked:
    """What a question asks a label for: its shape ("who", "does", "on", "many", "when", "sum"), the word asked by, and the stems it holds."""

    shape: str
    verb: str
    held: tuple[str, ...]


@dataclass(frozen=True)
class Fact:
    """The value a note gives, the words it is quoted from, and how much of the question its note is titled for."""

    value: str
    quote: str
    rank: int
    note_id: int
    content: str


def read(question: str, words: ask_claim.Words) -> Asked | None:
    """The label a question asks for; None for any other sentence."""
    said = " ".join((question or "").split())
    for shape, pattern in (("on", _WHO_ON), ("who", _WHO_IS), ("does", _WHO_DOES), ("many", _HOW_MANY), ("when", _WHEN), ("sum", _WHAT_SUM)):
        if m := pattern.match(said):
            held = tuple(words(m["rest"]))
            #: "What is my budget" names no trip or project, so one note's "Budget is $4,500" is not the answer to it.
            if not held or shape == "sum" and len(held) < 2:
                return None
            return Asked(shape, m.groupdict().get("verb", "").lower(), held)
    return None


def _doer(verb: str, label: str) -> bool:
    """The label that names who does the verb: "owns" is the Owner, "leads" the Lead or Leader, "manages" the Manager."""
    stem = re.sub(r"(?:es|s)$", "", verb) if not verb.endswith("ss") else verb
    return any(re.fullmatch(rf"{re.escape(s)}(?:e?rs?|ors?)?", label) for s in {stem, stem.removesuffix("e"), verb.removesuffix("s")} if len(s) > 2)


def _all_held(asked: tuple[str, ...], said: set[str]) -> bool:
    return all(ask_claim.same(w, said) for w in asked)


def _fields(words: ask_claim.Words, asked: Asked, content: str, about: set[str]) -> Iterator[tuple[str, str]]:
    """(the value, the words quoted) of each label in the note that is the one asked for."""
    for m in _LABEL.finditer(content):
        label = m["label"].strip()
        stems = set(words(label))
        quote = f"{label}: {m['value']}"
        if asked.shape == "does":
            if any(_doer(asked.verb, w) for w in label.lower().split()[:1]) and _all_held(asked.held, about | stems):
                yield m["value"], quote
        elif asked.shape == "on":
            if set(re.findall(r"[a-z]+", label.lower())) & _GROUP and _all_held(asked.held, about | stems):
                yield m["value"], quote
        elif stems and stems <= set(asked.held) and _all_held(asked.held, about | stems):
            if asked.shape not in _KINDS or _SAYS[asked.shape].search(label) or _typed(asked, m["value"]):
                yield m["value"], quote


def _stated(words: ask_claim.Words, asked: Asked, content: str, about: set[str]) -> Iterator[tuple[str, str]]:
    """"Budget is 4,500 pounds" for "what's the Orchard budget"; "Budget is approved" gives no sum, so it says nothing."""
    if asked.shape not in _KINDS:
        return
    for m in _IS.finditer(content):
        stems = set(words(m["label"]))
        if stems and stems <= set(asked.held) and _all_held(asked.held, about | stems) and _typed(asked, m["value"]):
            yield m["value"], m.group().strip(" -*\n")


def _typed(asked: Asked, value: str) -> str:
    """The one day or sum in a value: "16 November" of "16 November for the launch"; "" for none, or for two."""
    #: Read from a fixed morning: only the words are kept, never the day they come to.
    spans = [s for s in recognise.recognise(value, now=datetime(2000, 1, 1, 9)) if s.rank == 0 and s.kind in _KINDS[asked.shape]]
    return spans[0].text if len(spans) == 1 else ""


def _how_far(asked: Asked, value: str, now: datetime) -> str:
    """", in 44 days" after the day a deadline falls on; "" for any other value."""
    if asked.shape != "when":
        return ""
    day = next((s.value for s in recognise.recognise(value, now=now) if s.rank == 0 and s.kind in _KINDS["when"]), None)
    if day is None:
        return ""
    return f", {days_from_today(day.date() if isinstance(day, datetime) else day, now.date())}"


def _also(session: Session, words: ask_claim.Words, asked: Asked, best: Fact) -> str:
    """The line another note has on the same deadline, which a day alone leaves out: "the bricks are late"."""
    if asked.shape != "when":
        return ""
    for note_id, content, _title, sentences in ask_claim.notes(session, words):
        line = next((s for s in sentences if note_id != best.note_id and _all_held(asked.held, set(words(s)))), None)
        if line:
            return f"\n\n**Also:** {ask_focus.quoted(line)}, {ask_focus._cited(note_id, content)}."  # noqa: SLF001
    return ""


def _roles(words: ask_claim.Words, asked: Asked, content: str, about: set[str]) -> Iterator[tuple[str, str]]:
    """"Priya (PM)" for "who is the PM"."""
    if asked.shape != "who":
        return
    for m in _ROLE.finditer(content):
        role = set(words(m["role"])) or {m["role"].lower()}
        if role <= set(asked.held) and _all_held(asked.held, about | role):
            yield m["name"], m.group()


#: A dish feeds, serves or makes for the same number of people.
_SERVES = {"serve", "feed", "make"}


def _counts(words: ask_claim.Words, asked: Asked, content: str, about: set[str]) -> Iterator[tuple[str, str]]:
    """"Serves 4" for "how many does the soup serve"."""
    if asked.shape != "many" or not _all_held(asked.held, about):
        return
    verbs = _SERVES if asked.verb.rstrip("s") in _SERVES else {asked.verb}
    verbs = {w for v in verbs for w in words(v) or [v]}
    for sentence in ask_focus._sentences(content):  # noqa: SLF001
        m = re.search(r"\b(?P<verb>[A-Za-z]+)\s+(?:about\s+|up to\s+|around\s+)?(?P<n>\d+(?:\s?(?:-|–|to)\s?\d+)?)\b", sentence)
        if m and any(ask_claim.same(v, set(words(m["verb"])) | {m["verb"].lower().removesuffix("s")}) for v in verbs):
            yield m["n"], sentence


def _shown(asked: Asked, value: str) -> str:
    """The value the answer leads with; "" when a who question's label names nobody."""
    if asked.shape in _KINDS:
        return _typed(asked, value) or value
    if asked.shape == "many":
        return value
    if asked.shape == "on":
        return value if re.search(r"\b[A-Z][a-z]", value) else ""
    named = _NAMED.match(value)
    return named.group() if named else ""


def _facts(session: Session, words: ask_claim.Words, asked: Asked) -> Iterator[Fact]:
    from tessellate.repo import visible_notes

    for row in visible_notes.texts(session):
        content = row.content or ""
        heading = first_line.of(content)
        title = set(words(heading)) | set(words(row.tags or ""))
        about = title | set(words(content))
        for reader in (_fields, _stated, _roles, _counts):
            for value, quote in reader(words, asked, content, about):
                if shown := _shown(asked, value):
                    yield Fact(shown, quote, sum(ask_claim.same(w, title) for w in asked.held), row.id, content)


#: What the question calls the thing, for the words of it that no note has.
_WHOSE = re.compile(r"^(?:(?:the|my|our)\s+)?(?:(?P<before>.+?)(?:['’]s)?\s+)?(?P<label>deadline|due date|budget)(?:\s+(?:for|of|on)\s+(?:(?:the|my|our)\s+)?(?P<after>.+?))?$", re.I)


#: What kind of thing it is, which is no name: a note that says "project" does not name the harbor one.
_SORT_OF_THING = re.compile(r"\s+(?:project|plan|job|work|trip|event)$", re.I)


#: Words that pick one of several or ask for a sum of them, and name nothing: "the next deadline", "the total of my budget".
_PICKS = re.compile(
    r"\b(?:of|in|and|or|each|every|all|any|other|total|overall|whole|full|amount|average|next|last|first|final|new|old|original|current|"
    r"upcoming|previous|main|only|own|actual|exact|hard|real|monthly|weekly|yearly|annual|daily|this|that|it|\w+est)\b", re.I)


def _whose(question: str) -> tuple[str, str]:
    """("harbor", "deadline") of "when is the harbor deadline"; ("", "") when no thing is named."""
    said = " ".join(question.split())
    m = _WHEN.match(said) or _WHAT_SUM.match(said)
    named = _WHOSE.match(m["rest"]) if m else None
    thing = (named["after"] or named["before"] or "") if named else ""
    return ("", "") if not thing or _PICKS.search(thing) or named["before"] and _PICKS.search(named["before"]) else (thing, named["label"].lower())


#: Words one note and one question use for the same thing.
_SAME_THING = (
    ("thesis", "dissertation"), ("holiday", "vacation", "trip"), ("site", "website"), ("revamp", "redesign", "overhaul", "refresh", "rebuild"),
    ("flat", "apartment"), ("talk", "presentation"), ("assignment", "coursework", "essay"), ("car", "vehicle"), ("move", "relocation"),
)
#: How a line gives each label without its word: "hand in by 3 May" is a deadline.
_CUES = {"deadline": r"deadline|due|hand(?:ed)? in by|submit(?:ted)? by|submission", "due date": r"due|hand(?:ed)? in by|submit(?:ted)? by|deadline", "budget": r"budget"}


def _kin(word: str, words: ask_claim.Words) -> set[str]:
    """The stems of the word and of what else it is called."""
    return {stem for group in _SAME_THING if any(word in words(g) for g in group) for g in group for stem in words(g)} | {word}


def _near(session: Session, words: ask_claim.Words, wanted: list[str], label: str) -> tuple[int, str, str, str] | None:
    """(note id, content, the line, the note's word for the thing) of the line that gives the label for something called
    nearly the same; the one that shares most of the asked words."""
    cue = re.compile(rf"\b(?:{_CUES[label]})\b", re.I)
    best = None
    for note_id, content, title, sentences in ask_claim.notes(session, words):
        for line in sentences:
            said = set(words(line)) | set(title)
            hits = [w for w in wanted if _kin(w, words) & said]
            if hits and cue.search(line) and (best is None or len(hits) > best[0]):
                theirs = next((t for t in re.findall(r"[\w'’-]+", line) if any(set(words(t)) & (_kin(w, words) - {w}) for w in hits)), "")
                best = (len(hits), note_id, content, line, theirs)
    return best[1:] if best else None


def _unnamed(session: Session, words: ask_claim.Words, question: str, now: datetime) -> tuple[str, int | None, str] | None:
    """"When is the harbor deadline" where no note says harbor: said so, or the reader after this one gives another project's day.
    A word close to one a note has ("orchrd") is a slip, and is left to the readers that mend it."""
    from tessellate.repo import visible_notes

    thing, label = _whose(question)
    wanted = words(_SORT_OF_THING.sub("", thing))
    if not wanted:
        return None
    held = {w for row in visible_notes.texts(session) for w in words(f"{row.content or ''} {row.tags or ''}")}
    if any(ask_claim.same(w, held) or get_close_matches(w, held, 1, 0.75) for w in wanted):
        return None
    if near := _near(session, words, wanted, label):
        note_id, content, line, theirs = near
        days = _how_far(Asked("when", "", ()), line, now) if label != "budget" else ""
        lead = f"Your notes do not mention {thing}. The nearest is {theirs.lower() or 'this'}{days}"
        return f"{lead}: {ask_focus.quoted(line)}, {ask_focus._cited(note_id, content)}.", note_id, thing  # noqa: SLF001
    return f"No note mentions {thing}, so your notes give no {label} for it.", None, thing


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int | None, str] | None:
    """(the answer, the note it quotes, what was asked about) when one note labels the value asked for, or no note names the thing."""
    asked = read(question, words)
    if asked is None:
        return None
    facts = sorted(_facts(session, words, asked), key=lambda f: -f.rank)
    if not facts:
        return _unnamed(session, words, question, now)
    if len({f.value for f in facts if f.rank == facts[0].rank}) > 1:
        return None
    best = facts[0]
    text = f"{best.value}{_how_far(asked, best.value, now)}: {ask_focus.quoted(best.quote)}, {ask_focus._cited(best.note_id, best.content)}."  # noqa: SLF001
    return text + _also(session, words, asked, best), best.note_id, " ".join(asked.held)
