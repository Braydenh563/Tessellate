"""The Ask box's own answer as a turn's events (split from `ask_focus`, which `ask_claim` and `ask_slot` import: no cycle)."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, ask_slot, realise


def events(session: Session, question: str, history: list[dict] | None, now: datetime, words=None) -> list[dict] | None:  # noqa: ANN001
    """`said` as the turn's events, with a model or none (CHAT_PLAN decision 75): the answer, the note
    it quoted as its grounding, and the frame before with that note leading, so the next "it" is the
    same subject."""
    from tessellate.ai import grounding

    frame = ask_focus._framed(history)
    text = ask_focus.said(session, question, history, now) or _how_long(session, question, frame) or _whom(session, question, frame, history)
    if not text and words is None:
        return None
    if not text:
        judged = _judged(session, question, frame, now, words)
        if judged is None:
            return None
        text, frame = judged
    led, quote = _LINKED.search(text), _QUOTED.search(text)
    rows = [{"note_id": int(led.group(1)), "sentence": quote.group(1) if quote else text}] if led else []
    if led:
        frame = {**frame, "note_ids": [rows[0]["note_id"], *[i for i in frame.get("note_ids") or [] if i != rows[0]["note_id"]]]}
    cited = [{"type": "grounding", "sentences": rows, "next": [], "support": grounding.composed_support(None, rows), "exact": True}] if rows else []
    return [{"type": "answer", "delta": text}, *cited, {"type": "frame", "frame": frame}]


def _judged(session: Session, question: str, frame: dict, now: datetime, words) -> tuple[str, dict] | None:  # noqa: ANN001
    """A question that names its own thing, read once: a claim judged against the notes, or a slot
    (where, who, how much) filled from the sentence that holds it. The frame is that note."""
    judged = ask_claim.said(session, question, now, words) or ask_slot.said(session, question, now, words) or _slot_on(session, question, frame, now, words)
    return (judged[0], {"note_ids": [judged[1]], "subject": judged[2], "refs": []}) if judged else None


def _slot_on(session: Session, question: str, frame: dict, now: datetime, words) -> tuple | None:  # noqa: ANN001
    """"How much will it cost" after the dentist's answer: the slot asked of the framed subject."""
    subject = str(frame.get("subject") or "").strip()
    if not subject or not _IT.search(question or ""):
        return None
    return ask_slot.said(session, _IT.sub(f"the {subject}", question, count=1), now, words, framed=True)


def _how_long(session: Session, question: str, frame: dict) -> str | None:
    """"For how long" after "Staying at the Sakura Hostel": the span the framed sentence gives, quoted; "what
    days" after the cafe's pay: the weekdays it gives."""
    from tessellate.repo import visible_notes

    ids = [i for i in frame.get("note_ids") or [] if type(i) is int][:3]
    asked = " ".join((question or "").split())
    span = _SPAN if _LONG_ASK.match(asked) else _WEEKDAYS if _DAYS_ASK.match(asked) else None
    if not ids or span is None:
        return None
    marks = [w.lower() for w in (str(frame.get("place") or ""), *str(frame.get("subject") or "").split()) if len(w) > 3]
    return next((said for row in visible_notes.by_ids(session, ids) if (said := _span_said(row, marks, span))), None)


def _span_said(row, marks: list[str], span_re: re.Pattern) -> str | None:  # noqa: ANN001
    """The first sentence of `row` that names the framed subject and gives a span, said with its span leading."""
    for sentence in ask_focus._sentences(row.content or ""):
        span = span_re.search(sentence)
        if span and any(m in sentence.lower() for m in marks):
            said = sentence.strip().rstrip(".")
            return f"{span[0][:1].upper()}{span[0][1:]}: “{said}”, {ask_focus._cited(row.id, row.content or '')}."
    return None


def _whom(session: Session, question: str, frame: dict, history: list[dict] | None) -> str | None:
    """"To who" after "You owe Priya 20", "who am I going with" after the Japan trip: the person the framed
    sentence names (after the asked "with" or "to" when it has one), quoted."""
    from tessellate.repo import visible_notes

    asked = _WHOM.match(" ".join((question or "").split()))
    ids = [i for i in frame.get("note_ids") or [] if type(i) is int][:3]
    if not asked or not ids:
        return None
    #: "Who am I going with" asks a companion: "booked with Dr Patel" is not one, so the trip note answers (F13 a).
    going = bool(_GOING.search(question or ""))
    for sentence, row in _ranked(visible_notes.by_ids(session, ids), history):
        if going and not _GOING.search(sentence):
            continue
        if name := _person_in(sentence, (asked["a"] or asked["b"] or asked["c"]).lower()):
            quote = realise.shift_person(sentence.strip()).rstrip(".")
            return f"{name}: “{quote[:1].upper() + quote[1:]}”, {ask_focus._cited(row.id, row.content or '')}."
    return None


def _ranked(rows, history: list[dict] | None) -> list[tuple]:  # noqa: ANN001
    """The framed notes' sentences, those sharing most words with the last answer's lead first."""
    said = set(re.findall(r"[a-z]+", str(((history or [{}])[-1] or {}).get("answer") or "").split("\n", 1)[0].lower()))
    scored = [(len(said & set(re.findall(r"[a-z]+", s.lower()))), -n, s, row) for n, row in enumerate(rows) for s in ask_focus._sentences(row.content or "")]
    return [(s, row) for _, _, s, row in sorted(scored, key=lambda t: t[:2], reverse=True)]


_GOING = re.compile(r"\b(?:go(?:ing|es)?|went|travel(?:l?ing)?|fly(?:ing)?|flights?|coming|heading|driving|trip|holiday)\b", re.I)


def _person_in(sentence: str, prep: str) -> str:
    """The name after `prep` ("with Jess"), or for "to" the one a giving verb takes ("owe Priya")."""
    before = rf"\b{prep}" if prep != "to" else r"\b(?:to|owe|owes|pay|paid|give|gave|send|sent|lend|lent|tell|told)"
    found = re.search(rf"{before}\s+(?P<name>{_NAME})", sentence)
    return found["name"] if found and found["name"].split()[0].lower() not in _NOT_NAMES else ""


_NAME = r"(?:(?:Dr|Mr|Mrs|Ms)\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?"
_WHOM = re.compile(
    r"^(?:and\s+|so\s+)?(?:(?P<a>to|with|from|for)\s+whom?|who\s+(?P<b>with|to|from|for)"
    r"|who\s+(?:am i|are we|is it|was it|(?:do|did|will) (?:i|we) \w+(?: it| that| them)?)\s+(?:\w+ing\s+)?(?P<c>with|to|from|for))\??$", re.I)
_NOT_NAMES = frozenset("i you we the a an my our monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december".split())
_LONG_ASK = re.compile(r"^(?:and |so )?(?:for )?how long(?: for| is it| was it| will it be)?[?.!\s]*$", re.I)
_DAYS_ASK = re.compile(r"^(?:and |so )?(?:on )?(?:what|which) days?(?: (?:is it|are they|do i|am i|is that)(?: on| work(?:ing)?)?)?[?.!\s]*$", re.I)
_DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?"
_WEEKDAYS = re.compile(rf"\b{_DAY}(?:(?:, | and | or ){_DAY})*\b", re.I)
_SPAN = re.compile(r"\bfor (?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|a few|several) (?:nights?|days?|weeks?|months?|years?|hours?|minutes?)\b", re.I)
_IT = re.compile(r"\bit\b", re.I)
#: The note an answer names (`_cited`) and the sentence it quotes, read back for the grounding row.
_LINKED = re.compile(r"\]\(#/notes/(\d+)\)")
_QUOTED = re.compile(r"“([^”]+)”")
