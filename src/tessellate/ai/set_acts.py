"""Acts on a set of things (the 2026-12-22 audits): a tag off every note that has it, the
reminders of a week or about a subject cancelled or ticked, the two notes on a subject linked.

The one-thing readers looked for a note called "all" or a task called "s for this week". The
readings here carry the intents those readers do (untag, cancel, complete, link) with a `set`,
so the registry, the help and the Undo stay one. The card lists every thing it would change."""

from __future__ import annotations

import re
from sqlalchemy.orm import Session

from tessellate.ai import recognise, reminder_sets, task_acts, task_times
from tessellate.core.lazyre import lazy_compile
from tessellate.core.limits import CHANGE_MAX

_NOTES = r"(?:notes?|entr(?:y|ies))"
_EVERYWHERE = rf"(?:(?:all|every|each)(?: (?:single )?(?:one )?of)?(?: (?:my|the|our))?(?: single)? {_NOTES}|(?:my|the) {_NOTES[:-1]})|everything|everywhere|all of them)"
_OFF = r"(?:remove|take|delete|strip|drop|clear|untag|unlabel|get rid of)"
_UNTAG_ALL = lazy_compile(
    rf"^{_OFF} (?:the |my )?(?:(?:tags?|labels?) (?P<after>\S+(?: \S+){{0,4}}?)|(?P<before>\S+(?: \S+){{0,4}}?) (?:tags?|labels?)|(?P<hash>#\S+))(?: (?:from|off|on))+(?: of)? {_EVERYWHERE}$"
    rf"|^(?:untag|unlabel) (?P<bare>\S+(?: \S+)?) (?:from|off|on) {_EVERYWHERE}$",
    re.IGNORECASE,
)

_DROP = r"(?:cancel|delete|remove|clear(?: out| off)?|bin|scrap|drop|get rid of|dismiss|call off)"
_TICK = r"(?:complete|finish|tick(?: off)?|check off|cross off|mark(?: off)?|do)"
_ALL = r"(?:(?:all|every|each)(?: (?:one )?of)?(?: (?:my|the|our))?|my|the|our|both(?: my| the)?)"
_THING = r"(?:reminders?|alarms?|tasks?|to-?dos?|things)"
_DONE_TAIL = lazy_compile(r"(?: off)?(?: (?:as )?(?:done|complete|completed|finished))?$", re.IGNORECASE)
_REMINDER_SET = lazy_compile(
    rf"^(?P<verb>{_DROP}|{_TICK}) (?:(?P<all>{_ALL}) )?(?:(?P<lead>\S+(?: \S+){{0,3}}?) )?(?P<thing>{_THING}|everything|anything)"
    r"(?: (?:that(?: is|'s| are)|which are))?(?: (?P<how>due|for|on|from|about|with|to do with|regarding|before)(?: (?:on|for))? (?P<rest>\S.*)| (?P<bare>(?:this|next) \S+|today|tonight|tomorrow|overdue))?$",
    re.IGNORECASE,
)
_WINDOW_LEAD = lazy_compile(r"^(?P<when>(?:this|next) \w+|today|tonight|tomorrow|overdue|late|\w+day)(?:'s|s')?$", re.IGNORECASE)
#: "remove buy milk from my tasks" names one task, and "do I have anything on ..." asks.
_NOT_A_SUBJECT = lazy_compile(r"\b(?:from|off|out of|in|into|on|onto|to)\b|^(?:i|you|we|they|not)\b", re.IGNORECASE)
_LATE = frozenset({"overdue", "late", "past due", "missed"})

_LINK_SET = lazy_compile(
    r"^(?:link|connect|join) (?:both |all )?(?:of )?(?:the|my|these|those)? ?(?:two |2 |both )?(?:(?P<lead>\S+(?: \S+){0,4}?) notes|notes (?:about|on|called|named) (?P<about>\S.*?))(?: together| up| to each other)*$",
    re.IGNORECASE,
)


def _fold(text: str) -> str:
    return " ".join(str(text or "").replace("’", "'").split()).rstrip(" .!?")


def _read_untag(text: str) -> dict | None:
    found = _UNTAG_ALL.match(text)
    if not found:
        return None
    from tessellate.ai.commands_text import _tags

    tags = _tags(next(g for g in found.group("after", "before", "hash", "bare") if g))
    #: "Remove all tags from my notes" is every tag off (`set_words`), and no tag called "all".
    if not tags or {t.casefold() for t in tags} & {"all", "every", "any"}:
        return None
    return {"intent": "untag", "set": "tagged", "tags": tags, "about": ""}


def _read_reminders(text: str) -> dict | None:
    """The reminders of a time or a subject; every reminder there is, is `composer_calendar.bulk`'s."""
    ticked = bool(re.match(rf"{_TICK}\b", text, re.IGNORECASE))
    found = _REMINDER_SET.match(_DONE_TAIL.sub("", text) if ticked else text)
    if not found:
        return None
    said = {name: text or "" for name, text in found.groupdict().items()}
    loose = said["thing"].lower() in ("everything", "anything", "things")
    if not _many(said) or _NOT_A_SUBJECT.search(said["lead"]) or (loose and not ticked):
        return None
    which = _which(said)
    if not any(which.values()):
        return None
    #: "complete everything about the move" may be checklist lines or a goal: only what is due is a set of reminders.
    if loose and not (which["when"] or which.get("either")):
        return None
    phrase = " ".join(filter(None, (said[k] for k in ("all", "lead", "thing", "how", "rest", "bare"))))
    return {"intent": "complete" if ticked else "cancel", "set": "reminders", "phrase": phrase, **which}


def _many(said: dict[str, str]) -> bool:
    """"the boiler reminder" is one; "all boiler reminders", "every reminder" and "everything" are a set."""
    return said["thing"].lower().endswith(("s", "thing")) or bool(re.match(r"(?:every|each)\b", said["all"], re.IGNORECASE))


def _which(said: dict[str, str]) -> dict[str, str]:
    """The time, the subject, or the words that may be either, which the sentence picks the reminders by."""
    lead, rest, how = said["lead"].strip(), said["rest"].strip(), said["how"].lower()
    window = said["bare"] or (lead if _WINDOW_LEAD.match(lead) else "")
    if window:
        named = _WINDOW_LEAD.match(window)
        return {"when": (named.group("when") if named else window).lower(), "about": rest if how in ("about", "with", "regarding", "to do with") else ""}
    if not rest or how in ("about", "with", "regarding", "to do with"):
        return {"when": "", "about": rest or lead}
    if how == "for":
        return {"when": "", "about": lead, "either": rest}
    return {"when": f"{how} {rest}" if how == "before" else rest, "about": lead}


def _read_link(text: str) -> dict | None:
    found = _LINK_SET.match(text)
    about = found and (found.group("lead") or found.group("about") or "").strip()
    if not about or re.search(r"\b(?:to|and|with|related|similar)\b", about, re.IGNORECASE):
        return None
    return {"intent": "link", "set": "notes", "about": about}


def read(text: str) -> dict | None:
    """The set a sentence acts on, as the intent of the one-thing act with a `set`, or None."""
    said = _fold(text)
    return _read_untag(said) or _read_reminders(said) or _read_link(said)


# --- planning ----------------------------------------------------------------------------------


def _plan_untag(session: Session, parsed: dict, helpers: dict) -> dict:
    from tessellate import repo

    wanted = {t.casefold() for t in parsed["tags"]}
    named = " ".join(f"#{t}" for t in parsed["tags"])
    ids = [i for i, tags in repo.tags.tagged(session, limit=5000) if wanted & {t.casefold() for t in tags}]
    if not ids:
        return {"line": f"There is no note tagged {named}, so there is nothing to take off."}
    ok, skipped = helpers["split_allowed"](helpers["attached"](session, ids[:CHANGE_MAX]))
    label = f"Take {named} off " + (f"“{helpers['note_title'](ok[0].content, size=48)}”, the only note with it" if len(ids) == 1 else f"all {len(ids)} notes that have it")
    if len(ids) > CHANGE_MAX:
        label = f"Take {named} off the newest {len(ok)} of the {len(ids)} notes that have it"
    steps = [{"name": "tag_note", "arguments": {"note_ids": [e.id for e in ok], "remove": parsed["tags"]}}]
    return {"line": helpers["confirm"](label), "card": helpers["card"](label, steps, skipped, [helpers["item"](e) for e in ok])}


def _due_in(when: str, now) -> tuple[object, str] | None:  # noqa: ANN001
    """(a test for a due time, how to say it) for "today", "this week", "overdue" or "before friday"."""
    if when in _LATE:
        return lambda due: due < now, "overdue"
    before = when.startswith("before ")
    span = recognise.span(when.removeprefix("before "), now.date(), "future")
    if span is None:
        return None
    first, last = span[0], span[1]
    if before:
        return lambda due: due.date() < first, f"due {when}"
    return lambda due: first <= due.date() <= last, f"due {when.removeprefix('on ')}"


def _about_it(items: list[dict], about: str) -> list[dict]:
    wanted = task_acts._stems(about)
    return [i for i in items if wanted and wanted <= task_acts._stems(i["text"])]


def _chosen(items: list[dict], parsed: dict, now) -> tuple[list[dict], str]:  # noqa: ANN001
    """(the reminders the words name, how to say which)."""
    either, about, how_said = parsed.get("either") or "", parsed.get("about") or "", []
    when = either or parsed.get("when") or ""  # "for this week" is a time, "for the party" a subject
    due = _due_in(when, now) if when else None
    if due:
        items, how_said = [i for i in items if due[0](task_times.own_wall(i["due"]))], [due[1]]
    elif when:
        about = either or f"{about} {when}".strip()
    if about:
        items = _about_it(items, about)
        how_said.append(f"about “{about}”")
    return items, " ".join(how_said)


def _plan_reminders(session: Session, parsed: dict, helpers: dict, now) -> dict:  # noqa: ANN001
    items, which = _chosen(task_acts._reminders(session, False), parsed, now)
    if not items and (told := reminder_sets.described(session, parsed["phrase"], now)) and told[0]:
        #: "My low priority reminders", "the reminders with no note": what the table holds of them, not their words.
        items, which = told[0], told[1].replace("reminders", "", 1).strip()
    if not items:
        return {"line": f"You have no reminder {which}, so there is nothing to {'tick off' if parsed['intent'] == 'complete' else 'cancel'}."}
    if len(items) > CHANGE_MAX:
        return {"line": f"You have {len(items)} reminders {which}, more than I change in one go. Say a shorter time or a subject as well."}
    ticks = parsed["intent"] == "complete"
    count = f"the reminder {which}: “{items[0]['text']}”" if len(items) == 1 else f"{len(items)} reminders {which}"
    label = f"Mark {count} done" if ticks else f"Remove {count}"
    steps = [{"name": "complete_reminder", "arguments": {"reminder_id": i["id"], "done": True}} if ticks
             else {"name": "delete_reminder", "arguments": {"reminder_id": i["id"]}} for i in items]
    rows = [f"{i['text']}, {helpers['when_words'](task_times.own_wall(i['due']), now)}" for i in items]
    return {"line": helpers["confirm"](label), "card": helpers["card"](label, steps, items=rows if len(items) > 1 else None)}


def _plan_link(session: Session, parsed: dict, helpers: dict) -> dict:
    found = helpers["notes_about"](session, parsed["about"], False)
    named = [e for e in found if all(w in helpers["note_title"](e.content, size=200).lower() for w in helpers["words"](parsed["about"]))]
    found = named if len(named) >= 2 else found
    titles = [f"“{helpers['note_title'](e.content, size=48)}”" for e in found]
    if len(found) < 2:
        return {"line": f"Linking takes two notes, and I found {'only ' + titles[0] if titles else 'none'} about “{parsed['about']}”. Name both, like: link the boiler note to the plumber note."}
    if len(found) > 2:
        more = f" and {len(found) - 4} more" if len(found) > 4 else ""
        return {"line": f"{len(found)} notes are about “{parsed['about']}”: {', '.join(titles[:4])}{more}. Which two do you mean? Name both, like: link the boiler note to the plumber note."}
    ok, skipped = helpers["split_allowed"](found)
    if len(ok) < 2:
        return {"line": helpers["summarise_done"]([], skipped)}
    label = f"Link {titles[0]} and {titles[1]}"
    return {"line": helpers["confirm"](label), "card": helpers["card"](label, [{"name": "link_notes", "arguments": {"note_id": ok[0].id, "other_note_id": ok[1].id}}])}


def plan(session: Session, parsed: dict, helpers: dict, now) -> dict:  # noqa: ANN001
    """The card for a set, listing what it would change, or what there is instead."""
    if parsed["set"] == "tagged":
        return _plan_untag(session, parsed, helpers)
    return _plan_link(session, parsed, helpers) if parsed["set"] == "notes" else _plan_reminders(session, parsed, helpers, now)
