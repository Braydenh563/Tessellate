"""The empty Chat's welcome (L-chat-773), apart from `chat_extra` (at its size cap)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.api import chat_extra


def welcome_card(session: Session, now: datetime, names: tuple[str, ...]) -> dict:
    """The empty Chat's welcome (L-chat-773): the persona's own line for the time of day ("" for Atlas, whose
    title already names it), and one fact from the notebook, what is due today, else the newest note's title.
    Both "" for an empty notebook, whose starters say what to do first. `opens` is what the fact is about, so
    the page can make it a press: the first reminder due (`{"kind": "reminder", "id": n}`; its list shows the rest),
    `{"kind": "note", "id": n}`, or None."""
    from tessellate.ai import due_summary, persona_smalltalk, study

    line = persona_smalltalk.welcome(names, now.hour, "chat-empty", (), now.date().isoformat())
    due = [r for r in chat_extra._reminders(session) if due_summary.day_of(r, now) == due_summary.wall(now, now).date()]
    today = len(due)
    opens = None
    if today:
        opens = {"kind": "reminder", "id": min(due, key=lambda r: r["due_at"])["id"]}
        fact = "One reminder is due today." if today == 1 else f"{realise.count_word(today).capitalize()} reminders are due today."
    else:
        newest = [n for n in chat_extra._notes(session) if not n["archived"] and not n["draft"]][:1]
        title = realise.cut_title(study.title_of(newest[0]["content"]), 60) if newest else ""
        fact = f"Your newest note is “{title}”." if title else ""
        opens = {"kind": "note", "id": newest[0]["id"]} if title else None
    return {"line": line, "fact": fact, "opens": opens}
