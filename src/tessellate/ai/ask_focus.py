"""What a follow-up asks for, read once, and answered from the note the turn before was about (L-chat-938).

"What room?", "where is it?", "how much is that a month", "what does it cover", "what did she ask me" and
"which has fewer km" name no thing of their own: the thing is the last frame's. Each was searched by its
own words, so the question word became the subject ("room" found another note's room, "month" found
nothing). Here the question is read into an ask (where, a rate over a period, what a verb says, which of
two) and its focus; the framed notes' sentences are read for the typed span that answers it (a place, an
amount with its period, the sentence whose verb it is, two figures of one kind), and the answer leads with
that span and cites the note. None when the framed notes hold no such span: the turn goes on as before,
still bound to them (`SLOT_NOUNS` are never a subject to search for).

This is the first part of L-chat-936's analysis step: the ask types a follow-up needs. Dates, people and
first questions are still read by the composer's own readers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import quote_marks, realise, recognise, recognise_units, study
from tessellate.core.request_words import ASK_LEAD, IT
from tessellate.core.sentence_end import SENTENCE_GAP

#: The word a slot question asks with: what is asked for, never the thing asked about. "What room?" after
#: the mid sem is the mid sem's room, not a search for a note holding "room".
SLOT_NOUNS = frozenset({"room", "place", "venue", "location", "building", "hall", "address", "price", "cost", "amount", "time", "date", "day"})

_END = r"(?:\s+again)?[?.!\s]*$"
_WHERE = re.compile(
    rf"{ASK_LEAD}(?:where(?:(?:'s| is| was| will| would| does| did)(?: {IT})?(?: be| held| on| happening| happen| take place)?)?(?: at)?"
    rf"|(?:what|which) (?P<slot>room|place|venue|location|building|hall)(?: (?:is|was|will) {IT}(?: be)?(?: in| at| held in| held at)?)?){_END}", re.I)
_PER = re.compile(rf"{ASK_LEAD}(?:how much|what)(?:'s| is| was| does| would| will)? {IT}(?: be| cost| come to| work out (?:to|at|as))?\s+(?P<per>[a-z ]+?){_END}", re.I)
_VERB = re.compile(rf"{ASK_LEAD}what (?:does|did|do|will|has|have) (?P<who>it|that|this|she|he|they) (?P<verb>[a-z]+?)(?:s|ed)?(?: (?P<obj>me|us)(?: (?:to do|for))?)?{_END}", re.I)
#: "How much will it cost", "for how long": the framed note's own price or length (L-chat-1906).
_COST = re.compile(rf"{ASK_LEAD}how much (?:will|does|would|did) {IT} cost(?: me)?{_END}", re.I)
_LONG = re.compile(rf"{ASK_LEAD}(?:for )?how long(?: for| is {IT}| will {IT} be)?{_END}", re.I)
_WHICH = re.compile(
    rf"{ASK_LEAD}which(?: one| of them| of the two)?(?: (?:has|is|was|had|costs?|cost|is the|has the))?(?: (?:the|a))?"
    rf"\s+(?P<dir>fewer|fewest|less|least|lower|lowest|cheaper|cheapest|smaller|smallest|more|most|higher|highest|dearer|dearest|bigger|biggest|pricier)(?: (?P<of>[a-z][a-z ]*?))?{_END}", re.I)
_LOW = frozenset({"fewer", "fewest", "less", "least", "lower", "lowest", "cheaper", "cheapest", "smaller", "smallest"})
_PRICE_WORDS = frozenset({"cheaper", "cheapest", "dearer", "dearest", "pricier"})
#: A place said plainly: a preposition, then words up to the next clause. Dates, times and amounts are
#: the recogniser's, so a phrase that overlaps one of its spans is not a place ("at 2pm", "in April").
_AT = re.compile(r"\b(?:in|at|inside|outside|near)\s+(?P<place>(?:the |my |our |a )?[\w'’-]+(?: [\w'’-]+){0,4}?)(?=\s+(?:on|at|in|from|with|for|by|and|but|to)\b|[,.;:!?)]|$)")
_NOT_A_PLACE = frozenset({"all", "full", "case", "total", "time", "advance", "general", "fact", "mind", "order", "touch", "least", "most", "first", "particular", "which", "that", "this", "it"})
_COST_BEFORE = re.compile(r"(?:costs?|priced at|is|was|for|at|asking)\s+[£$€]?$", re.I)
_SUBJECT_END = re.compile(r"\s+(?:has|have|had|is|was|are|costs?|comes?|at|with)\b|[:,(]")
#: Periods to a year, by the days the recogniser reads for "a week", "a month", "a year".
_PER_YEAR = ((1, 365, "day"), (7, 52, "week"), (14, 26, "fortnight"), (30, 12, "month"), (91, 4, "quarter"), (365, 1, "year"))


@dataclass(frozen=True)
class Ask:
    """A follow-up's ask: its kind ("where", "per", "verb", "which") and what it focuses on."""

    kind: str
    focus: str = ""
    who: str = ""
    low: bool = False


def read(question: str, now: datetime) -> Ask | None:
    """The ask of a follow-up that names no thing of its own; None for any other sentence."""
    said = " ".join((question or "").split())
    if _WHERE.match(said):
        return Ask("where")
    if _COST.match(said):
        return Ask("cost")
    if _LONG.match(said):
        return Ask("long")
    if (per := _PER.match(said)) and (period := _period(per["per"], now)):
        return Ask("per", period)
    if which := _WHICH.match(said):
        price = which["dir"].lower() in _PRICE_WORDS or bool(re.search(r"\bcosts?\b", said, re.I))
        return Ask("which", "" if price else (which["of"] or "").strip().lower(), low=which["dir"].lower() in _LOW)
    if verb := _VERB.match(said):
        return Ask("verb", verb["verb"].lower(), who=verb["who"].lower())
    return None


def _framed(history: list[dict] | None) -> dict:
    return next((t["frame"] for t in reversed((history or [])[-3:]) if isinstance((t or {}).get("frame"), dict)), {})


def said(session: Session, question: str, history: list[dict] | None, now: datetime) -> str | None:
    """The follow-up answered from the notes the last frame holds, read again by id (client input, so a
    binned or private note is never reached); None when it is no such follow-up or they do not say."""
    from tessellate.repo import visible_notes

    frame = _framed(history)
    ids = [i for i in frame.get("note_ids") or [] if type(i) is int][:3]
    ask = read(question, now) if ids else None
    rows = visible_notes.by_ids(session, ids) if ask else []
    return answer(ask, [(row.id, row.content or "") for row in rows], str(frame.get("subject") or ""), now) if rows else None


def answer(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    """The ask answered from `notes`: the typed span first, then the note it is from."""
    reader = {"where": _where, "cost": _cost, "long": _long, "per": _per, "verb": _verb, "which": _which}[ask.kind]
    return reader(ask, notes, subject, now)


def _sentences(content: str) -> list[str]:
    return [s.strip() for s in SENTENCE_GAP.split(content) if s.strip() and not s.lstrip().startswith("#")]


def opening(text: str) -> str:
    """The text as it opens a sentence: a capital first, but a name that starts small on purpose stays ("iCloud", "eBay")."""
    return text if re.match(r"[a-z][A-Z]", text) else text[:1].upper() + text[1:]


def quoted(sentence: str) -> str:
    """A note's sentence quoted back: said to the person, opening as a sentence does, its own marks inside ours."""
    return quote_marks.quoted(opening(realise.shift_person(sentence).rstrip(".")))


def _cited(note_id: int, content: str) -> str:
    #: The one reader of a note's name (study.note_title, F13), not a ninth.
    return f"from your [{study.note_title(content, size=60) or 'that'}](#/notes/{note_id}) note"


def led(value: str, sentence: str, note_id: int, content: str) -> str:
    """The value asked for, then the sentence it stands in. A label and its value ("Deadline: Monday 18 January for the
    launch") say nothing the value has not: the line alone is the answer, never the same words twice."""
    label, colon, rest = sentence.strip().rstrip(".").partition(":")
    if colon and len(label.split()) <= 4 and rest.strip().lower() == value.strip().rstrip(".").lower():
        return f"{opening(label)}: {rest.strip()}, {_cited(note_id, content)}."
    return f"{value}: {quoted(sentence)}, {_cited(note_id, content)}."


def _spans(sentence: str, now: datetime) -> list:
    return [s for s in recognise.recognise(sentence, now=now) if s.rank == 0]


def _period(words: str, now: datetime) -> str:
    """"a month", "per month", "each week": the period's name, read by the recogniser."""
    phrase = re.sub(r"^(?:per|each|every)\s+", "a ", words.strip().lower())
    found = [s for s in _spans(phrase, now) if s.kind == "duration" and isinstance(s.value, timedelta)]
    return _named(found[0].value) if len(found) == 1 and found[0].end - found[0].start >= len(phrase) - 1 else ""


def _named(span: timedelta) -> str:
    return min(_PER_YEAR, key=lambda p: abs(p[0] - span.days))[2]


def _a_year(name: str) -> int:
    return next(p[1] for p in _PER_YEAR if p[2] == name)


def _figure(value: float, sign: str) -> str:
    whole = abs(value - round(value)) < 0.005
    return f"{sign}{round(value):,}" if whole else f"{sign}{value:,.2f}"


def _about(subject: str, sentence: str) -> bool:
    words = [w for w in re.findall(r"[a-z]{3,}", subject.lower())]
    return not words or any(w in sentence.lower() for w in words)


def _ordered(notes: list[tuple[int, str]], subject: str) -> list[tuple[int, str, str]]:
    """(note id, content, sentence), the sentences that name the subject first."""
    rows = [(note_id, content, s) for note_id, content in notes for s in _sentences(content)]
    return sorted(rows, key=lambda row: not _about(subject, row[2]))


# --- where ------------------------------------------------------------------------------------------


def _place(sentence: str, now: datetime) -> str:
    spans = _spans(sentence, now)
    for found in _AT.finditer(sentence):
        start, end = found.start("place"), found.end("place")
        typed = [s for s in spans if s.start < end and s.end > start and s.kind not in ("place", "person")]
        head = found["place"].lower().split()
        head = head[1:] if head[0] in ("the", "my", "our", "a") and len(head) > 1 else head
        if not typed and head[0] not in _NOT_A_PLACE and not head[0].isdigit():
            return found["place"]
    named = [s.text for s in spans if s.kind == "place"]
    return named[0] if named else ""


def _where(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    for note_id, content, sentence in _ordered(notes, subject):
        if place := _place(sentence, now):
            lead = place[0].upper() + place[1:]
            return f"{lead}: {quote_marks.quoted(realise.shift_person(sentence))}, {_cited(note_id, content)}."
    return None


# --- an amount over another period ------------------------------------------------------------------


def _rate(sentence: str, now: datetime) -> tuple[float, str, str, str] | None:
    """(amount, its sign, the period's name, the words as written) for "1,140 a year" or "$45 a month"."""
    spans = sorted(_spans(sentence, now), key=lambda s: s.start)
    for amount, period in zip(spans, spans[1:]):
        if amount.kind in ("money", "number") and period.kind == "duration" and isinstance(period.value, timedelta) and 0 <= period.start - amount.end <= 5:
            value = amount.value[0] if isinstance(amount.value, tuple) else amount.value
            sign = amount.text[0] if amount.text[:1] in "£$€¥" else ""
            return float(value), sign, _named(period.value), sentence[amount.start:period.end]
    return None


def _per(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    for note_id, content, sentence in _ordered(notes, subject):
        rate = _rate(sentence, now)
        if rate is None:
            continue
        value, sign, period, written = rate
        if period == ask.focus:
            return f"That is the figure as written: {written}, {_cited(note_id, content)}."
        over = value * _a_year(period) / _a_year(ask.focus)
        #: Twelve months are a year and seven days a week, exactly; weeks to months or years are not.
        same_scale = {period, ask.focus} <= {"month", "quarter", "year"} or {period, ask.focus} <= {"day", "week", "fortnight"}
        exact = same_scale and abs(over * 100 - round(over * 100)) < 1e-6
        return f"That is {'' if exact else 'about '}{_figure(over, sign)} a {ask.focus}: {written}, {_cited(note_id, content)}."
    return None


# --- a price and a length ----------------------------------------------------------------------------


def _first_sentence(notes: list[tuple[int, str]], subject: str, holds: Callable[[str], str]) -> str | None:
    for note_id, content, sentence in _ordered(notes, subject):
        if span := holds(sentence):
            return f"{opening(span)}: {realise.shift_person(sentence).rstrip('.')}, {_cited(note_id, content)}."
    return None


def _cost(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    def priced(sentence: str) -> str:
        found = re.search(r"\bcosts?\s+(?P<sum>[£$€]?\d[\d,.]*)", sentence, re.I)
        return found["sum"].rstrip(".,") if found else ""

    return _first_sentence(notes, subject, priced)


def _long(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    return _first_sentence(notes, subject, recognise_units.stay_length)


# --- what a verb says -------------------------------------------------------------------------------


def _verb(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    forms = re.compile(rf"\b{re.escape(ask.focus)}(?:s|es|d|ed|ing)?\b", re.I)
    person = ask.who in ("she", "he", "they")
    for note_id, content, sentence in _ordered(notes, subject):
        found = forms.search(sentence)
        #: "What did she ask me" is what she asked: "Ask Karen for leave" is the writer's own to-do, not hers.
        if found and not (person and found.start() == 0):
            return f"{realise.shift_person(sentence).rstrip('.')}, {_cited(note_id, content)}."
    return None


# --- which of two -----------------------------------------------------------------------------------


def _figures(sentence: str, ask: Ask, now: datetime) -> tuple[float, str] | None:
    """The figure of the asked kind in one sentence: a quantity in the asked unit, else its price."""
    for span in _spans(sentence, now):
        if ask.focus and span.kind == "quantity" and span.text.lower().endswith(ask.focus):
            return float(span.value[0]), span.text
        if not ask.focus and (span.kind == "money" or (span.kind == "number" and _COST_BEFORE.search(sentence[:span.start]))):
            return float(span.value[0] if isinstance(span.value, tuple) else span.value), span.text
    return None


def _thing(sentence: str) -> str:
    end = _SUBJECT_END.search(sentence)
    return re.sub(r"^(?:the|a|an|my)\s+", "", sentence[: end.start()] if end else "", flags=re.I).strip()


def _which(ask: Ask, notes: list[tuple[int, str]], subject: str, now: datetime) -> str | None:
    for note_id, content in notes:
        rows = [(figure[0], figure[1], _thing(s)) for s in _sentences(content) if (figure := _figures(s, ask, now))]
        rows = sorted([r for r in rows if r[2]], key=lambda r: r[0], reverse=not ask.low)
        if len(rows) >= 2 and rows[0][0] != rows[1][0]:
            (_, shown, name), (_, other_shown, other) = rows[0], rows[1]
            more = "fewer" if ask.low else "more"
            lead = f"The {name} has {more} {ask.focus}" if ask.focus else f"The {name} {'is cheaper' if ask.low else 'costs more'}"
            return f"{lead}: {shown}, against {other_shown} for the {other}, {_cited(note_id, content)}."
    return None
