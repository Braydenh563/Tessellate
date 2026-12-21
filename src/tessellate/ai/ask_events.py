"""The Ask box's own answer as a turn's events (split from `ask_focus`, which `ask_claim` and `ask_slot` import: no cycle)."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, ask_slot


def events(session: Session, question: str, history: list[dict] | None, now: datetime, words=None) -> list[dict] | None:  # noqa: ANN001
    """`said` as the turn's events, with a model or none (CHAT_PLAN decision 75): the answer, the note
    it quoted as its grounding, and the frame before with that note leading, so the next "it" is the
    same subject."""
    from tessellate.ai import grounding

    frame = ask_focus._framed(history)
    text = ask_focus.said(session, question, history, now) or _how_long(session, question, frame)
    if not text and words is None:
        return None
    if not text:
        #: A question that names its own thing, read once: a claim judged against the notes, or a slot
        #: (where, who, how much) filled from the sentence that holds it. The frame is that note.
        judged = ask_claim.said(session, question, now, words) or ask_slot.said(session, question, now, words) or _slot_on(session, question, frame, now, words)
        if judged is None:
            return None
        text, frame = judged[0], {"note_ids": [judged[1]], "subject": judged[2], "refs": []}
    led, quote = _LINKED.search(text), _QUOTED.search(text)
    rows = [{"note_id": int(led.group(1)), "sentence": quote.group(1) if quote else text}] if led else []
    if led:
        frame = {**frame, "note_ids": [rows[0]["note_id"], *[i for i in frame.get("note_ids") or [] if i != rows[0]["note_id"]]]}
    cited = [{"type": "grounding", "sentences": rows, "next": [], "support": grounding.composed_support(None, rows), "exact": True}] if rows else []
    return [{"type": "answer", "delta": text}, *cited, {"type": "frame", "frame": frame}]


def _slot_on(session: Session, question: str, frame: dict, now: datetime, words) -> tuple | None:  # noqa: ANN001
    """"How much will it cost" after the dentist's answer: the slot asked of the framed subject."""
    subject = str(frame.get("subject") or "").strip()
    if not subject or not _IT.search(question or ""):
        return None
    return ask_slot.said(session, _IT.sub(f"the {subject}", question, count=1), now, words, framed=True)


def _how_long(session: Session, question: str, frame: dict) -> str | None:
    """"For how long" after "Staying at the Sakura Hostel": the span the framed sentence gives, quoted."""
    from tessellate.repo import visible_notes

    ids = [i for i in frame.get("note_ids") or [] if type(i) is int][:3]
    if not ids or not _LONG_ASK.match(" ".join((question or "").split())):
        return None
    marks = [w.lower() for w in (str(frame.get("place") or ""), *str(frame.get("subject") or "").split()) if len(w) > 3]
    return next((said for row in visible_notes.by_ids(session, ids) if (said := _span_said(row, marks))), None)


def _span_said(row, marks: list[str]) -> str | None:  # noqa: ANN001
    """The first sentence of `row` that names the framed subject and gives a span, said with its span leading."""
    for sentence in ask_focus._sentences(row.content or ""):
        span = _SPAN.search(sentence)
        if span and any(m in sentence.lower() for m in marks):
            said = sentence.strip().rstrip(".")
            return f"{span[0][:1].upper()}{span[0][1:]}: “{said}”, {ask_focus._cited(row.id, row.content or '')}."
    return None


_LONG_ASK = re.compile(r"^(?:and |so )?(?:for )?how long(?: for| is it| was it| will it be)?[?.!\s]*$", re.I)
_SPAN = re.compile(r"\bfor (?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|a few|several) (?:nights?|days?|weeks?|months?|years?|hours?|minutes?)\b", re.I)
_IT = re.compile(r"\bit\b", re.I)
#: The note an answer names (`_cited`) and the sentence it quotes, read back for the grounding row.
_LINKED = re.compile(r"\]\(#/notes/(\d+)\)")
_QUOTED = re.compile(r"“([^”]+)”")
