"""The Ask box's own answer as a turn's events (split from `ask_focus`, which `ask_claim` and `ask_slot` import: no cycle)."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.core.note_marks import NOTE_LINK
from tessellate.ai import ask_claim, ask_compare, ask_field, ask_finished, ask_focus, ask_item, ask_meals, ask_people, ask_priced, ask_sentence, ask_shape, ask_slot


def events(
    session: Session, question: str, history: list[dict] | None, now: datetime, words=None, frame_of=None, attempt: int = 0,  # noqa: ANN001
) -> list[dict] | None:
    """`said` as the turn's events, with a model or none (CHAT_PLAN decision 75): the answer, the note
    it quoted as its grounding, and the frame before with that note leading, so the next "it" is the
    same subject. `frame_of`: the composer's frame of a question read once, handed in by the chat route
    (this module does not reach into the composer, tests/test_composer_boundary.py)."""
    from tessellate.ai import grounding

    text = ask_focus.said(session, question, history, now) or ask_people.followed(session, question, history, words) or ask_item.followed(session, question, history)
    frame = ask_focus._framed(history)
    if not text and (words is None or frame_of is None):
        return None
    if not text:
        #: A question that names its own thing, read once: a claim judged against the notes, or a slot
        #: (where, who, how much) filled from the sentence that holds it. The frame is that note.
        readers = (ask_meals, ask_compare, ask_priced, ask_shape, ask_finished, ask_claim, ask_field, ask_people, ask_item, ask_sentence, ask_slot)
        judged = next((found for reader in readers if (found := reader.said(session, question, now, words))), None)
        if judged is None:
            return None
        text, frame = judged[0], frame_of(question, judged[1], judged[2])
    text = _said_again(text, attempt)
    rows = _rows(text)
    if rows:
        frame = {**frame, "note_ids": [rows[0]["note_id"], *[i for i in frame.get("note_ids") or [] if i != rows[0]["note_id"]]]}
    cited = [grounding.listed_event(rows)] if rows else []
    return [{"type": "answer", "delta": text}, *cited, {"type": "frame", "frame": frame}]


#: The sentence an answer quotes, read back for the grounding row.
_QUOTED = re.compile(r"“([^”]+)”")
#: A line shown as the note wrote it: a quoted line or a list item.
_SHOWN = re.compile(r"^(?:> |[-*+] |\d+\. )(?P<said>.*\S)", re.M)


#: "40,000 euro: “Budget is 40,000 euro”, from your [Harbor project](#/notes/1) note.": one line, one note.
_LED = re.compile(r"(?P<lead>[^“”\n]+?)(?P<mark>[:.]) “(?P<quote>[^“”\n]+)”, from your (?P<note>\[[^\]\n]+\]\(#/notes/\d+\) note)\.")


def _said_again(text: str, attempt: int) -> str:
    """The same fact in the other order for every second press of Try again, as the composer's own answers do."""
    led = _LED.fullmatch(text) if attempt % 2 else None
    if led is None:
        return text
    #: What the quote says already is not said before it too; a "No" or a worked-out figure still leads.
    lead = "" if led["lead"].lower() in led["quote"].lower() else f"{led['lead']}{led['mark']} "
    return f"{lead}{'your' if lead.endswith(': ') else 'Your'} {led['note']} says “{led['quote']}”."


#: Where the line is from, which is no part of the line.
_SOURCE = re.compile(r", from your \[(?P<name>[^\]]*)\]\([^)]*\)(?: \w+)?\.$")


def _rows(text: str) -> list[dict]:
    """The grounding rows of an answer: each sentence it quotes with the note named after it, else the lines it shows."""
    led = [int(i) for i in NOTE_LINK.findall(text)]
    quoted = _QUOTED.findall(text)
    if not led:
        return []
    if quoted:
        return [{"note_id": i, "sentence": q} for i, q in zip(led, quoted, strict=False)]
    shown = [m["said"] for m in _SHOWN.finditer(text)]
    said, source = _SOURCE.sub("", text), _SOURCE.search(text)
    #: "$120, from your [Signed up for swimming lessons, 8 weeks, $120] note": the note's name is the line it stands in.
    if source and said.lower() in source["name"].lower():
        said = source["name"].rstrip("…")
    return [{"note_id": led[0], "sentence": s} for s in shown or [said]]
