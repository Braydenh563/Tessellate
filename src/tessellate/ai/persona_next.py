"""What a built-in persona's job adds to a composed answer, no model (L-chat-952).

Coach promises "one concrete next step" and Analyst promises numbers set out
clearly (`librarian.BUILTIN_PERSONAS`). Without a model the composer kept only
their bookend phrases, so here the job is done from the notebook itself: the
Coach appends the first open task of the notes the answer drew on, else the
soonest waiting reminder; the Analyst sets the sentences that carry a number
out as a list. Each is facts from the notes, never an invented one.
`signs_off` says whether the turn ends the chat ("thanks", "bye"): only then
does a persona close with its sign-off line (`persona_answer.dressed`).
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import study

_SIGN_OFF = re.compile(r"^\W*(?:ok(?:ay)? )?(?:thanks?|thank you|thx|ty|cheers|bye|goodbye|good night|see (?:ya|you)|that'?s all|that'?ll do)\b", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_MARKUP = re.compile(r"^\s*(?:[-*#>|]|\d+\.|\*\*)")


def signs_off(question: str) -> bool:
    """Whether the person is ending the chat or thanking it."""
    return len((question or "").split()) <= 5 and bool(_SIGN_OFF.match(question or ""))


def next_step(session: Session, contents: list[str]) -> str:
    """"Next step: <task>." from the first open task of `contents` (the notes the answer drew on), else the
    soonest waiting reminder; "" when nothing is open."""
    for content in contents:
        if tasks := study.open_tasks(content):
            return f"Next step: {tasks[0].rstrip('.')}."
    from tessellate.core.database import Reminder

    row = session.scalars(select(Reminder).where(Reminder.done.is_(False), Reminder.deleted_at.is_(None)).order_by(Reminder.due_at)).first()
    if row is None or not (row.text or "").strip():
        return ""
    when = f" ({row.due_at:%a %d %b})" if row.due_at else ""
    return f"Next step: {row.text.strip().rstrip('.')}{when}."


def listed(text: str) -> str:
    """`text` with each plain sentence that carries a number set out as a bullet, when two or more do."""
    out: list[str] = []
    counted = 0
    for paragraph in text.split("\n\n"):
        sentences = _SENTENCE.split(paragraph.strip())
        if _MARKUP.match(paragraph) or len(sentences) < 2:
            out.append(paragraph)
            continue
        numbered = [s for s in sentences if re.search(r"\d", s)]
        if len(numbered) < 2:
            out.append(paragraph)
            continue
        counted += len(numbered)
        rest = " ".join(s for s in sentences if s not in numbered)
        out.append("\n".join(([rest] if rest else []) + [f"- {s}" for s in numbered]))
    return "\n\n".join(out) if counted else text


def dress(req, result: dict, text: str, voice, chat: str, **kept) -> str:  # noqa: ANN001
    """`persona_answer.dressed` with the persona's job done: the Analyst's list, the Coach's next step, and a
    closing line only when the person signed off."""
    from tessellate.ai import persona_answer
    from tessellate.core.database import Entry

    names = tuple(voice.names)
    step = ""
    if "analyst" in names:
        text = listed(text)
    if "coach" in names:
        ids = list(dict.fromkeys(row.get("note_id") for row in result.get("grounding") or []))
        notes = [req.session.get(Entry, i) for i in ids if i is not None]
        step = next_step(req.session, [n.content or "" for n in notes if n is not None])
    return persona_answer.dressed(text, voice, chat, signoff=signs_off(req.question), step=step, **kept)
