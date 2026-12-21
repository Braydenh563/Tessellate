"""The follow-ups a note says to do, for "do I need to follow up on anything?" (L-chat-1894).

The open-loops answer (`composer_plan._left`) counts reminders and unticked checklist items; a line of
prose such as "Follow up with the Deloitte recruiter next Monday" is neither, so it said All clear over
it. Only a line that says to do it counts: "good follow-up questions keep a chat going" is about
follow-ups, not one to do (L-chat-676).
"""

from __future__ import annotations

import re

from tessellate.ai import composer_frame, realise
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core.lazyre import lazy_compile

_LINE = lazy_compile(
    r"^\W*(?:(?:i |we )?(?:need|have|must|should|want|ought) to |remember to |don't forget to |to do:? )?"
    r"(?:follow[- ]up (?:with|on)|chase(?: up)?|get back to|check in with|call back)\b", re.I)
_ASK = lazy_compile(r"\bfollow(?:ing)?[- ]?up\b|\bchase\b|\bget back to\b", re.I)


def _lines(ctx: Ctx) -> list[tuple[str, dict]]:
    from tessellate.ai.composer_read import read_note  # noqa: PLC0415

    views = [(view, note) for i, note in enumerate(ctx.notes[:300]) if (view := read_note(note, i))]
    return [(s.text.strip().rstrip("."), note) for view, note in views for s in view.sentences if s.kind != "task" and _LINE.search(s.text)]


def reply(ctx: Ctx, reminders: list, tasks: list, clear: str) -> Reply | None:
    """"Yes: follow up with ... (Follow ups)", then what else is open; `clear` when nothing is open at all; None
    when the reminders and checklist items are the answer."""
    found = _lines(ctx) if _ASK.search(ctx.question or "") else []
    if not found:
        return None if reminders or tasks else Reply(clear)
    lead = "; ".join(f"{text} ([{composer_frame.name_of(note)}](#/notes/{note['id']}))" for text, note in found[:3])
    also = [realise.counted(n, word) for n, word in ((len(reminders), "reminder"), (len(tasks), "unticked checklist item")) if n]
    return Reply(f"Yes: {lead[:1].lower()}{lead[1:]}." + (f" Also open: {' and '.join(also)}." if also else ""))
