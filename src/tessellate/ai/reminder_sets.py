"""The priority of a reminder, or of every reminder a phrase describes, set from Chat (L-chat-7401): "set all reminders due
this week to high priority", "make the dentist reminder low priority".

Which reminders is read the way a question about them is (`query_answer`), so "my overdue reminders" are the ones that
question lists; one named by its words is `task_acts.pick`'s. Only open reminders are changed, and one Undo gives each its
own old priority back."""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import query_answer, query_kinds, query_run, task_acts, task_times
from tessellate.ai.query_read import Plan
from tessellate.core.lazyre import lazy_compile
from tessellate.core.limits import CHANGE_MAX

INTENTS = frozenset({"reminder_priority"})
OWN_STEPS = frozenset({"set_priorities"})

_LEVELS = {"high": "high", "highest": "high", "top": "high", "higher": "high", "urgent": "high", "important": "high", "normal": "normal", "medium": "normal", "regular": "normal", "default": "normal",
           "low": "low", "lowest": "low", "lower": "low"}
_LEVEL = rf"(?P<level>{'|'.join(sorted(_LEVELS, key=len, reverse=True))})"
_SET = r"(?:set|make|mark|change|turn|put|flag|move|switch|bump|give|push|drop|lower|raise)"
_WAYS = tuple(lazy_compile(rf"^{way}$", re.IGNORECASE) for way in (
    rf"{_SET} (?:the )?priority (?:of|for|on) (?P<x>.+?) (?:to|as) (?:a )?{_LEVEL}(?: priority)?",
    rf"{_SET} (?P<x>.+?)(?:'s)? priority (?:to |as )?(?:a )?{_LEVEL}",
    rf"{_SET} (?P<x>.+?) (?:to |as |at |on )?(?:a |the )?{_LEVEL}[- ]priority",
    #: "Urgent" and "important" are said of a note as well, so these need the word reminder.
    rf"{_SET} (?P<x>.*\breminders?\b.*?) (?:to |as |at )?{_LEVEL}",
))
_RAISE = lazy_compile(r"^(?P<down>de-?)?prioriti[sz]e (?P<x>.*\breminders?\b.*)$", re.IGNORECASE)
_THING = lazy_compile(r"\b(?:reminders?|tasks?|to-?dos?|alarms?)\b", re.IGNORECASE)
_MANY = lazy_compile(r"\b(?:reminders|tasks|to-?dos|alarms)\b|^(?:every|each)\b", re.IGNORECASE)
_NAME = lazy_compile(r"^(?:(?:the|my|our|a)\s+)+|\s+(?:reminder|task|to-?do|alarm)$|^(?:reminder|task)\s+(?:to|for|about|called)\s+", re.IGNORECASE)
_ELSEWHERE = lazy_compile(r"\b(?:notes?|goals?|topics?|nodes?|boards?|documents?|docs?)\b", re.IGNORECASE)


def read(text: str) -> dict | None:
    said = " ".join(str(text or "").replace("’", "'").split()).strip(" .!?")
    if found := _RAISE.match(said):
        level, phrase = "low" if found.group("down") else "high", found.group("x")
    else:
        found = next((m for way in _WAYS if (m := way.match(said))), None)
        if found is None:
            return None
        level, phrase = _LEVELS[found.group("level").lower()], found.group("x").strip()
    if _ELSEWHERE.search(phrase) or not phrase:
        return None
    return {"intent": "reminder_priority", "priority": level, "phrase": phrase, "about": _NAME.sub("", _NAME.sub("", phrase)).strip() or phrase, "kind": "reminder", "many": bool(_MANY.search(phrase))}


def described(session: Session, phrase: str, now: datetime) -> tuple[list[dict], str] | None:
    """(the open reminders a phrase describes, how to say which), or None when the tables do not read it."""
    book = query_kinds.book(session, now)
    plan = query_answer.understood(_THING.sub(lambda m: "reminders", phrase, count=1), book)
    if not isinstance(plan, Plan) or plan.kind != "reminder" or plan.agg or plan.group or plan.part or plan.sides:
        return None
    ids = {row["id"] for row in query_run.run(plan, book).rows}
    return [i for i in task_acts._reminders(session, False) if i["id"] in ids], query_kinds.noun_of(plan.conds, "reminders")  # noqa: SLF001


def _each_named(session: Session, parsed: dict, helpers: dict) -> tuple[list[dict], str] | None:
    """"Dentist and call Anna": each by its own words, or None when one of them is no reminder."""
    names = [n for n in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", parsed["about"]) if n]
    items = [task_acts.pick(session, {**parsed, "about": name}, helpers["note_title_of"])[0] for name in names] if len(names) > 1 else []
    return (list({i["id"]: i for i in items}.values()), "reminders") if items and all(items) else None


def _the_described(session: Session, parsed: dict, now: datetime) -> tuple[list[dict], str] | None:
    """"The overdue reminder": the one a table reading gives, or all of them when there are more."""
    phrase = re.sub(r"\breminder\b", "reminders", re.sub(r"^(?:the|my)\s+", "my ", parsed["phrase"], flags=re.I), flags=re.I)
    found = described(session, phrase, now) if "reminders" in phrase else None
    return found if found and found[0] else None


def _chosen(session: Session, parsed: dict, helpers: dict, now: datetime) -> tuple[list[dict], str]:
    """(the reminders named, what they are called), or ([], what to say instead)."""
    if not parsed["many"]:
        item, say = task_acts.pick(session, parsed, helpers["note_title_of"])
        return ([item], "") if item else _each_named(session, parsed, helpers) or _the_described(session, parsed, now) or ([], say)
    found = described(session, parsed["phrase"], now)
    if found is None:
        return [], f"I could not tell which reminders “{parsed['phrase']}” means. Name one by its words, or say a time, like “my reminders due this week”."
    return found if found[0] else ([], f"You have no open {found[1].replace('reminders', 'reminder', 1)}, so there is nothing to change.")


def plan(session: Session, parsed: dict, helpers: dict) -> dict:
    now, level = helpers["now"](), parsed["priority"]
    items, which = _chosen(session, parsed, helpers, now)
    if not items:
        return {"line": which}
    held = priorities(session, [i["id"] for i in items])
    todo = [i for i in items if held.get(i["id"]) != level]
    if not todo:
        return {"line": f"“{items[0]['text']}” is {level} priority already." if len(items) == 1 else f"All {len(items)} {which} are {level} priority already."}
    now_on = todo[:CHANGE_MAX]
    count = f"“{now_on[0]['text']}”" if len(now_on) == 1 else f"{len(now_on)}{f' of {len(todo)}' if len(todo) > CHANGE_MAX else ''} {which}"
    label = f"Set {count} to {level} priority"
    line = helpers["confirm"](label)
    if already := len(items) - len(todo):
        line += f" {already} more {'is' if already == 1 else 'are'} {level} priority already."
    if len(todo) > CHANGE_MAX:
        line += f" I change {CHANGE_MAX} at a time, so say it again for the other {len(todo) - CHANGE_MAX}."
    rows = [f"{i['text']}, {helpers['when_words'](task_times.own_wall(i['due']), now)}, now {held[i['id']]}" for i in now_on]
    return {"line": line, "card": helpers["card"](label, [{"name": "set_priorities", "arguments": {"priorities": {str(i["id"]): level for i in now_on}}}], items=rows)}


def priorities(session: Session, ids: list[int]) -> dict[int, str]:
    from sqlalchemy import select

    from tessellate.core.database import Reminder

    return {i: str(p or "normal") for i, p in session.execute(select(Reminder.id, Reminder.priority).where(Reminder.id.in_(ids)))}


def run_step(session: Session, args: dict) -> dict:
    """Give each reminder its priority; Undo is the same step with the old ones."""
    from fastapi import HTTPException

    from tessellate.entry import reminders

    wanted = {int(i): str(p) for i, p in dict(args["priorities"]).items()}
    was = priorities(session, list(wanted))
    if not was:
        return {"error": "Those reminders are gone." if len(wanted) > 1 else "That reminder is gone."}
    try:
        for reminder_id in was:
            #: restore=True: only the priority changes, so a reminder already past due keeps its time.
            reminders.update(session, reminder_id, reminders.ReminderUpdate(priority=wanted[reminder_id], restore=True))
    except HTTPException as exc:
        return {"error": str(exc.detail)}
    levels = set(wanted.values())
    named = f"reminder {task_acts._named(session, next(iter(was)))}" if len(was) == 1 else f"{len(was)} reminders"  # noqa: SLF001
    return {"label": f"Set {named} to {next(iter(levels))} priority" if len(levels) == 1 else f"Gave {named} their old priorities back",
            "undo": {"tool": "set_priorities", "arguments": {"priorities": {str(i): p for i, p in was.items()}}}}
