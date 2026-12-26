"""Rename a reminder, a goal or list, or a document from Chat, with or without a model (L-chat-933):
"rename the reminder “Call Sam” to Ring Sam", "rename the goal “Run 5k” to Run 10k", "rename the
document “Trip plan” to Rome trip". `frame_refs` says "rename it" the same way after an answer that named
one of them.

Same shape as `goal_acts`: the reader finds the sentence, the planner resolves the title against the live
things (a private one is never matched by a sentence) and draws the card that waits for Confirm. A goal or
list is renamed by the agent's own `edit_goals`; a reminder and a document by this module's own steps
(`OWN_STEPS`), each handing back the rename the other way as its Undo. A board, a note, a tag and a chat
have their own rename acts, so they are not named here.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"reminder_rename", "goal_rename", "doc_rename"})
OWN_STEPS = frozenset({"rename_reminder", "rename_document"})

_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*rename\s+(?:the\s+|my\s+)?"
_KIND = r"(?P<kind>reminder|goal|list|document|doc)"
_TAIL = r"\s+(?:to|as|into)\s+[“\"]?(?P<new>.+?)[”\"]?\W*$"
#: Quoted first (a title may hold " to "), then the bare forms: kind then name, name then kind.
_QUOTED = lazy_compile(rf"{_LEAD}{_KIND}\s+[“\"](?P<old>[^”\"]+)[”\"]{_TAIL}", re.I)
_BARE_FIRST = lazy_compile(rf"{_LEAD}{_KIND}\s+(?P<old>.+?){_TAIL}", re.I)
_BARE_LAST = lazy_compile(rf"{_LEAD}(?P<old>.+?)\s+{_KIND}{_TAIL}", re.I)
_INTENT = {"reminder": "reminder_rename", "goal": "goal_rename", "list": "goal_rename", "document": "doc_rename", "doc": "doc_rename"}
_MAX = 200
#: A kind word with one slip ("rename the gol Learn Spanish to ..."), kind first only: the typo-routing
#: contract (`tests/test_typo_routing.py`). An everyday word ("last", "lost") or a name is never read as one.
_SLIPPED = lazy_compile(rf"{_LEAD}(?P<kind>[a-z]{{3,9}})\s+(?P<old>.+?){_TAIL}", re.I)


def _slipped_kind(word: str) -> str | None:
    """The kind word `word` is one slip from, or None."""
    from tessellate.ai.common_words import WORDS
    from tessellate.ai.spelling import distance

    low = word.lower()
    if low in WORDS or word[:1].isupper():  # a name ("Lisa") is the title, not a slipped "list"
        return None
    near = [k for k in ("reminder", "goal", "list", "document") if abs(len(k) - len(low)) <= 1 and distance(low, k) <= 1.0]
    return near[0] if len(near) == 1 else None


def read(text: str) -> dict | None:
    """The rename `text` is, or None."""
    said = " ".join((text or "").split())
    found = _QUOTED.match(said) or _BARE_FIRST.match(said) or _BARE_LAST.match(said)
    kind = found.group("kind").lower() if found else None
    if not found and (found := _SLIPPED.match(said)):
        kind = _slipped_kind(found.group("kind"))
    if not found or kind is None:
        return None
    old, new = found.group("old").strip(" “”\""), found.group("new").strip()[:_MAX]
    if not old or not new:
        return None
    return {"intent": _INTENT[kind], "kind": kind, "old": old, "new": new}


def _card(c: dict, label: str, name: str, arguments: dict) -> dict:
    return {"line": c["confirm"](label), "card": c["card"](label, [{"name": name, "arguments": arguments}])}


def _reminder(session: Session, parsed: dict, c: dict) -> dict:
    from tessellate.ai import reminder_private
    from tessellate.ai.surface_acts import _one
    from tessellate.core.database import Reminder

    kept = session.scalars(select(Reminder).where(Reminder.deleted_at.is_(None))).all()
    rows = [(r.id, " ".join((r.text or "").split())) for r in reminder_private.nameable(session, kept)]
    by_text = {t: i for i, t in rows}
    name, why = _one(list(by_text), parsed["old"])
    if name is None:
        return {"line": f"I found no reminder called “{parsed['old'][:50]}”." if why == "none" else why}
    if sum(1 for _, t in rows if t == name) > 1:
        return {"line": f"More than one reminder is called “{name[:50]}”. Rename it from the Reminders page."}
    return _card(c, f"Rename the reminder “{name[:50]}” to “{parsed['new'][:50]}”", "rename_reminder", {"reminder_id": by_text[name], "text": parsed["new"]})


def _document(session: Session, parsed: dict, c: dict) -> dict:
    from tessellate.ai.surface_acts import _one
    from tessellate.core.database import Document

    rows = session.execute(select(Document.id, Document.title).where(Document.is_private.is_(False), Document.deleted_at.is_(None))).all()
    by_title = {t: i for i, t in rows}
    name, why = _one(list(by_title), parsed["old"])
    if name is None:
        return {"line": f"I found no document called “{parsed['old'][:50]}”." if why == "none" else why}
    if sum(1 for _, t in rows if t == name) > 1:
        return {"line": f"More than one document is called “{name[:50]}”. Rename it from the Library."}
    return _card(c, f"Rename the document “{name[:50]}” to “{parsed['new'][:50]}”", "rename_document", {"document_id": by_title[name], "title": parsed["new"]})


def _goal(session: Session, parsed: dict, c: dict) -> dict:
    from tessellate.ai import goal_acts

    goal, refusal = goal_acts._goal(session, parsed["old"])  # noqa: SLF001
    if refusal and parsed["kind"] == "list":
        #: "rename the reading list to Books" with no such list, and a note titled "Reading list": the note is meant.
        note = c["plan"](session, {"intent": "rename", "about": f"{parsed['old']} list", "single": True, "title": parsed["new"]})
        return note if note.get("card") else refusal
    if refusal:
        return refusal
    if parsed["kind"] in ("goal", "list") and goal.kind != parsed["kind"]:
        return {"line": f"“{goal.title[:50]}” is a {goal.kind}, not a {parsed['kind']}."}
    if goal.title == parsed["new"]:
        return {"line": f"The {goal.kind} is called “{goal.title[:50]}” already."}
    return _card(c, f"Rename the {goal.kind} “{goal.title[:50]}” to “{parsed['new'][:50]}”", "edit_goals", {"action": "rename", "goal": str(goal.id), "value": parsed["new"]})


def plan(session: Session, parsed: dict, c: dict) -> dict:
    """The line and card for one of `INTENTS`. `c` is `commands`' lending."""
    if parsed["intent"] == "reminder_rename":
        return _reminder(session, parsed, c)
    return _goal(session, parsed, c) if parsed["intent"] == "goal_rename" else _document(session, parsed, c)


def run_step(session: Session, name: str, args: dict) -> dict:
    """Run one of `OWN_STEPS`: {"label", "undo"}, or {"error"}. Undo is the same step with the old words."""
    from tessellate.core.database import Document, Reminder, utcnow

    text = " ".join(str(args.get("text" if name == "rename_reminder" else "title") or "").split())
    if not text:
        return {"error": "Say the new name."}
    if name == "rename_reminder":
        row = session.scalars(select(Reminder).where(Reminder.id == int(args["reminder_id"]))).first()
        if row is None or row.deleted_at is not None:
            return {"error": "That reminder is gone."}
        before, row.text = row.text, text[:500]
        label, key, ident = f"Renamed the reminder “{before[:40]}” to “{text[:40]}”", "text", {"reminder_id": row.id}
    else:
        row = session.scalars(select(Document).where(Document.id == int(args["document_id"]))).first()
        if row is None or row.deleted_at is not None or row.is_private:
            return {"error": "That document is gone."}
        before, row.title, row.updated_at = row.title, text[:200], utcnow()
        label, key, ident = f"Renamed the document “{before[:40]}” to “{text[:40]}”", "title", {"document_id": row.id}
    session.commit()
    return {"label": label, "undo": {"tool": name, "arguments": {**ident, key: before}}}
