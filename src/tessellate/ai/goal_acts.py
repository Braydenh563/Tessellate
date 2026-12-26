"""Goals from Chat, with or without a model (L-chat-290, L-chat-282): "make a
goal called Learn Spanish with steps vocab and verbs", "add verbs to the Learn
Spanish goal", "tick vocab on the Learn Spanish goal", "finish the Learn
Spanish goal".

Same shape as `template_acts`: the reader finds the sentence, the planner
resolves it against the Goals table and draws the card that waits for Confirm.
The steps are the agent's own `edit_goals` (tools/tool_goals.py), so a tick
said here and a tick pressed in the Goals tab are one write, and its Undo is
the tool's. Every phrasing names the word "goal": a bare "add milk to my list"
belongs to the tasks and reminders readers.
"""

from __future__ import annotations

import difflib
import re

from tessellate.ai import goal_asks
from tessellate.core.lazyre import lazy_compile
from tessellate.core.request_words import ACT_LEAD, QUOTE_CLOSE, QUOTE_OPEN

INTENTS = frozenset({"goal_link", "goal_set", "make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete", "goal_progress"})

_G = r"(?:my\s+|the\s+)?(?P<g>.+?)\s+goal"
_MAKE = lazy_compile(
    rf"{ACT_LEAD}(?:(?:make|create|start|set up|add|set|i want|i need)\s+(?:me\s+)?(?:a\s+|an\s+)?(?:new\s+)?goal(?:\s+(?:called|named|to|for))?|new goal:?)\s+{QUOTE_OPEN}(?P<name>.+?){QUOTE_CLOSE}"
    r"(?:\s+(?:with|having)\s+(?:the\s+)?(?:steps?|items?|tasks?)\s+(?P<steps>.+?))?\W*$", re.I)
_ADD = lazy_compile(rf"{ACT_LEAD}add\s+(?:a\s+|the\s+)?(?:(?:step|item)\s+)?(?:called\s+)?{QUOTE_OPEN}(?P<step>.+?){QUOTE_CLOSE}\s+(?:to|onto|on)\s+{_G}\W*$", re.I)
#: "add a step to the golf goal: practise putting" (L-chat-732): the step after the colon.
_ADD_COLON = lazy_compile(rf"{ACT_LEAD}add\s+(?:a\s+|an\s+)?(?:step|item|task)\s+(?:to|onto|on)\s+{_G}\s*:\s*{QUOTE_OPEN}(?P<step>.+?){QUOTE_CLOSE}\W*$", re.I)
_TICK = lazy_compile(
    rf"{ACT_LEAD}(?P<verb>tick(?:\s+off)?|check\s+off|cross\s+off|untick|un-tick|uncheck)\s+(?:the\s+)?(?:step\s+)?{QUOTE_OPEN}(?P<step>.+?){QUOTE_CLOSE}\s+(?:on|in|from|of|for)\s+{_G}\W*$", re.I)
_MARK = lazy_compile(rf"{ACT_LEAD}mark\s+(?:the\s+)?(?:step\s+)?{QUOTE_OPEN}(?P<step>.+?){QUOTE_CLOSE}\s+(?:as\s+)?(?P<state>done|complete|finished|not done)\s+(?:on|in|for)\s+{_G}\W*$", re.I)
_FINISH = lazy_compile(rf"{ACT_LEAD}(?P<verb>finish|reopen|re-open)\s+{_G}\W*$", re.I)
_FINISH_MARK = lazy_compile(rf"{ACT_LEAD}mark\s+{_G}\s+(?:as\s+)?(?P<state>done|complete|finished)\W*$", re.I)
_DELETE = lazy_compile(rf"{ACT_LEAD}(?:delete|remove|bin|get rid of)\s+{_G}\W*$", re.I)
#: "delete the list “Groceries”": kind first, so "delete the groceries list" stays a note's to read (L-chat-934).
_DELETE_LIST = lazy_compile(rf"{ACT_LEAD}(?:delete|remove|bin|get rid of)\s+(?:the\s+|my\s+)?list\s+[“\"](?P<g>[^”\"]+)[”\"]\W*$", re.I)


#: What the words call a thing, where it is not the kind itself.
_KIND_SAID = {"doc": "document", "whiteboard": "board", "mindmap": "map", "mind map": "map"}
_KIND_WORD = {"map": "mind map"}
_LINK = lazy_compile(
    rf"{ACT_LEAD}(?P<verb>link|attach|connect|tie|unlink|detach)\s+(?:the\s+|my\s+)?{QUOTE_OPEN}(?P<note>.+?){QUOTE_CLOSE}\s+(?P<kind>note|document|doc|(?:white)?board|mind\s*map|map|bookmark|contact|reminder|recording)\s+(?:to|onto|from)\s+(?:{QUOTE_OPEN}(?P<step>.+?){QUOTE_CLOSE}\s+on\s+)?{_G}\W*$", re.I)


_PERIOD = r"(?P<value>daily|weekly|monthly|every\s+day|every\s+week|every\s+month|each\s+day|each\s+week|each\s+month)"
_REPEAT = lazy_compile(rf"{ACT_LEAD}(?:make|set)\s+(?:my\s+|the\s+)?(?P<g>.+?)\s+list\s+(?:to\s+)?repeat\s+{_PERIOD}\W*$", re.I)
_REPEAT_OFF = lazy_compile(rf"{ACT_LEAD}(?:stop|end)\s+(?:my\s+|the\s+)?(?P<g>.+?)\s+list\s+repeating\W*$", re.I)
_TERM = lazy_compile(
    rf"{ACT_LEAD}(?:make|set)\s+(?:my\s+|the\s+)?(?P<g>.+?)\s+goal\s+(?:to\s+be\s+|to\s+|a\s+|an\s+)?(?P<value>[a-z]+)(?:[- ]term|\s+goal)?\W*$", re.I)
_WORD_OF = {"day": "daily", "week": "weekly", "month": "monthly"}


def _read_set(said: str) -> dict | None:
    """"make the Chores list repeat weekly", "stop the Chores list repeating", "make the Learn Greek goal long term"."""
    if found := _REPEAT.match(said):
        value = found.group("value").lower()
        return {"intent": "goal_set", "goal": found.group("g").strip(), "field": "repeat", "value": _WORD_OF.get(value.split()[-1], value)}
    if found := _REPEAT_OFF.match(said):
        return {"intent": "goal_set", "goal": found.group("g").strip(), "field": "repeat", "value": ""}
    if (found := _TERM.match(said)) and (term := _term_of(found.group("value"))):
        return {"intent": "goal_set", "goal": found.group("g").strip(), "field": "term", "value": term}
    return None


def _term_of(word: str) -> str | None:
    """The term `word` names, or is one slip from ("log" is "long": the speller leaves "log" alone, it is a word the
    commands use); None for any other word, so "make the Harbor goal public" is not a term."""
    from tessellate.repo import goal_repeat

    return next(iter(difflib.get_close_matches(word.lower(), goal_repeat.TERMS, n=1, cutoff=0.75)), None)


def _read_link(said: str) -> dict | None:
    """"link the Harbor report note to vocab on the Learn Spanish goal" (the step is optional), or "unlink ... from"."""
    found = _LINK.match(said)
    if not found:
        return None
    off = found.group("verb").lower() in ("unlink", "detach")
    kind = " ".join(found.group("kind").lower().split())
    kind = _KIND_SAID.get(kind, kind)
    return {"intent": "goal_link", **({} if kind == "note" else {"kind": kind}), "note": found.group("note").strip(), "goal": found.group("g").strip(), "step": (found.group("step") or "").strip(), "on": not off}


def _steps(text: str) -> list[str]:
    parts = re.split(r"\s*(?:,|;|\band\b)\s*", text or "", flags=re.I)
    return [p.strip(" .“”\"") for p in parts if p.strip(" .“”\"")][:20]


#: "log 12 km on my running goal": a goal keeps no figures, so it is the counter "running km" (L-general-3070).
_FIGURE = lazy_compile(r"(?:please\s+)?(?:log|record|track)\s+(?P<n>[1-9]\d{0,3})\s+(?P<u>[a-z]+)\s+(?:on|to|for|towards|against)\s+(?:the |my )?(?P<g>.+?)\s+goal\W*$", re.I)


def read(text: str) -> dict | None:
    """The goal act `text` is, or None."""
    said = " ".join((text or "").split())
    if linked := _read_link(said):
        return linked
    if found := _FIGURE.match(said):
        return {"intent": "counter", "name": f"{found.group('g')} {found.group('u')}", "n": int(found.group("n")), "for_goal": True}
    if asked := goal_asks.read_progress(said):
        return asked
    if setting := _read_set(said):
        return setting
    if found := _MAKE.match(said):
        name, when = goal_asks.split_name(found.group("name"))
        return {"intent": "make_goal", "name": name[:120], "steps": _steps(found.group("steps") or ""), **({"when": when} if when else {})}
    return _read_step(said)


def _read_step(said: str) -> dict | None:
    """The step, tick, finish or delete act in `said`, or None."""
    if (found := _ADD_COLON.match(said)) or (found := _ADD.match(said)):
        return {"intent": "goal_step", "goal": found.group("g").strip(), "step": found.group("step").strip()}
    if found := _TICK.match(said):
        return {"intent": "goal_tick", "goal": found.group("g").strip(), "step": found.group("step").strip(), "done": not found.group("verb").lower().startswith(("un", "uncheck"))}
    if found := _MARK.match(said):
        return {"intent": "goal_tick", "goal": found.group("g").strip(), "step": found.group("step").strip(), "done": found.group("state").lower() != "not done"}
    if found := _FINISH_MARK.match(said):
        return {"intent": "goal_finish", "goal": found.group("g").strip(), "done": True}
    if found := _FINISH.match(said):
        return {"intent": "goal_finish", "goal": found.group("g").strip(), "done": found.group("verb").lower() == "finish"}
    if found := _DELETE_LIST.match(said):
        return {"intent": "goal_delete", "goal": found.group("g").strip(), "kind": "list"}
    if found := _DELETE.match(said):
        return {"intent": "goal_delete", "goal": found.group("g").strip()}
    return None


def _goal(session, words: str):  # noqa: ANN001, ANN202
    """The one goal or list `words` names, or the line saying why not."""
    from tessellate.repo import Invalid, goals

    try:
        return goals.find_by_words(session, words), None
    except Invalid as exc:
        return None, {"line": str(exc.detail)}


def _named(goal, size: int = 50) -> str:  # noqa: ANN001
    """"the goal “Learn piano”", "the list “Groceries”": each by its own kind (L-general-4735)."""
    return f"the {goal.kind} “{goal.title[:size]}”"


def _step_of(session, goal, words: str):  # noqa: ANN001, ANN202
    from tessellate.repo import goals

    want, part = words.lower().strip(), "item" if goal.kind == "list" else "step"
    items = goals.items_of(session, goal.id)
    hits = [i for i in items if want == i.text.lower()] or [i for i in items if want in i.text.lower()]
    if len(hits) == 1:
        return hits[0], None
    if not hits:
        return None, {"line": f"T{_named(goal)[1:]} has no {part} like “{words[:50]}”."}
    return None, {"line": f"{len(hits)} {part}s of “{goal.title[:50]}” match “{words[:50]}”: " + "; ".join(i.text[:40] for i in hits[:5]) + ". Say more of the words."}


def _card(c: dict, label: str, arguments: dict) -> dict:
    return {"line": c["confirm"](label), "card": c["card"](label, [{"name": "edit_goals", "arguments": arguments}])}


def _plan_make(parsed: dict, c: dict) -> dict:
    steps = parsed["steps"]
    due = goal_asks.target_date(parsed.get("when") or "", c["today"]()) if parsed.get("when") else ""
    label = f"Make the goal “{parsed['name']}”" + (f" with {len(steps)} step{'' if len(steps) == 1 else 's'}: {', '.join(steps)}" if steps else "") + (f", target {due}" if due else "")
    return _card(c, label, {"action": "make_goal", "goal": parsed["name"], "items": steps, **({"target_date": due} if due else {})})


def _plan_finish(goal, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    if parsed["done"] == bool(goal.done_at):
        return {"line": f"T{_named(goal)[1:]} is {'finished' if goal.done_at else 'open'} already."}
    return _card(c, f"{'Finish' if parsed['done'] else 'Reopen'} {_named(goal)}", {"action": "finish" if parsed["done"] else "reopen", "goal": str(goal.id)})


def _plan_tick(session, goal, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    item, refusal = _step_of(session, goal, parsed["step"])
    if refusal:
        return refusal
    title = goal.title[:50]
    if parsed["done"] == bool(item.done_at):
        return {"line": f"“{item.text[:50]}” is {'ticked' if item.done_at else 'not ticked'} already on “{title}”."}
    return _card(c, f"{'Tick off' if parsed['done'] else 'Untick'} “{item.text[:50]}” on {_named(goal)}", {"action": "tick" if parsed["done"] else "untick", "goal": str(goal.id), "item": item.text})


def _link_target(session, parsed: dict):  # noqa: ANN001
    """`(note, goal, item, refusal)` for a link phrase: the note, or the thing of another kind, by its title (never a
    private one), the goal, the step."""
    from tessellate.ai import open_acts
    from tessellate.repo import goal_links

    goal, refusal = _goal(session, parsed["goal"])
    if refusal:
        return None, None, None, refusal
    name, kind = parsed["note"][:50], parsed.get("kind") or "note"
    word = _KIND_WORD.get(kind, kind)
    rows = open_acts._candidates(session, kind) if kind in goal_links.ENTRY_KINDS else [{"id": i, "title": title} for i, title in goal_links.named(session, kind).items()]  # noqa: SLF001
    found = open_acts._matches(rows, parsed["note"])  # noqa: SLF001
    if len(found) != 1:
        return None, None, None, {"line": f"I found no {word} called “{name}”." if not found else f"{len(found)} {word}s match “{name}”: " + "; ".join(r["title"][:40] for r in found[:5]) + ". Say more of the title."}
    item = None
    if parsed["step"]:
        item, refusal = _step_of(session, goal, parsed["step"])
    return found[0], goal, item, refusal


def _plan_link(session, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    """Link a note, or a thing of another kind, to a goal or one of its steps, or take it off."""
    from tessellate.repo import goal_links

    note, goal, item, refusal = _link_target(session, parsed)
    if refusal:
        return refusal
    kind = parsed.get("kind") or "note"
    word = _KIND_WORD.get(kind, kind)
    held = goal_links.held(session, goal.id, kind, note["id"], item.id if item else None)
    where = f"“{item.text[:50]}” on {_named(goal)}" if item else _named(goal)
    if held == parsed["on"]:
        return {"line": f"The {word} “{note['title'][:50]}” is {'already linked to' if held else 'not linked to'} {where}."}
    label = f"{'Link' if parsed['on'] else 'Unlink'} the {word} “{note['title'][:50]}” {'to' if parsed['on'] else 'from'} {where}"
    return _card(c, label, {"action": "link_note" if parsed["on"] else "unlink_note", "goal": str(goal.id), "note_id": note["id"], **({} if kind == "note" else {"kind": kind}), **({"item": item.text} if item else {})})


def _plan_set(goal, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    field, value, title = parsed["field"], parsed["value"], goal.title[:50]
    if field == "repeat" and goal.kind != "list":
        return {"line": f"“{title}” is a goal, and only a list repeats. A goal can have a term instead."}
    if getattr(goal, field) == value:
        return {"line": f"“{title}” is {'set to ' + value if value else 'not set'} already."}
    label = (f"Make the list “{title}” repeat {value}" if value else f"Stop the list “{title}” repeating") if field == "repeat" else f"Set the term of {_named(goal)} to {value or 'none'}"
    return _card(c, label, {"action": f"set_{field}", "goal": str(goal.id), "value": value})


def plan(session, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    """The line and card for one of `INTENTS`. `c` is `commands`' lending."""
    intent = parsed["intent"]
    if intent == "goal_link":
        return _plan_link(session, parsed, c)
    if intent == "make_goal":
        return _plan_make(parsed, c)
    goal, refusal = _goal(session, parsed["goal"])
    if refusal:
        return refusal
    title = goal.title[:50]
    if intent == "goal_progress":
        return {"line": goal_asks.progress_line(session, goal)}
    if intent == "goal_set":
        return _plan_set(goal, parsed, c)
    if intent == "goal_step":
        return _card(c, f"Add “{parsed['step'][:50]}” to {_named(goal)}", {"action": "add", "goal": str(goal.id), "item": parsed["step"]})
    if intent == "goal_finish":
        return _plan_finish(goal, parsed, c)
    if intent == "goal_delete":
        if parsed.get("kind") == "list" and goal.kind != "list":
            return {"line": f"“{title}” is a goal, not a list."}
        return _card(c, f"Delete {_named(goal)}", {"action": "delete", "goal": str(goal.id)})
    return _plan_tick(session, goal, parsed, c)


def or_step(session, parsed: dict, planned: dict, c) -> dict:  # noqa: ANN001
    """A task plan that found no task, or a goal's step when the words name one (L-chat-732)."""
    if "card" not in planned and str(planned.get("line") or "").startswith("I found no"):
        return step_anywhere(session, parsed, c) or planned
    return planned


def step_anywhere(session, parsed: dict, c: dict) -> dict | None:  # noqa: ANN001
    """"mark fix the driver slice as done" where the words are a goal's step, not a task (L-chat-732): the one
    open (or, to reopen, ticked) step of any goal whose text says so, as the tick card. None when no step fits
    or two goals share it, so the task reader's own line stands."""
    from sqlalchemy import select

    from tessellate.core.database import Goal
    from tessellate.repo import goals

    want = " ".join(str(parsed.get("about") or "").lower().split()).strip(" .")
    if not want or parsed.get("kind") == "reminder":
        return None
    reopen = parsed.get("intent") == "uncomplete"
    rows = [(g, i) for g in session.scalars(select(Goal)) for i in goals.items_of(session, g.id) if bool(i.done_at) == reopen]
    hits = [r for r in rows if r[1].text.lower() == want] or [r for r in rows if want in r[1].text.lower()]
    if len(hits) != 1:
        return None
    goal, item = hits[0]
    return _card(c, f"{'Untick' if reopen else 'Tick off'} “{item.text[:50]}” on {_named(goal)}", {"action": "untick" if reopen else "tick", "goal": str(goal.id), "item": item.text})


_KIND_TAIL = lazy_compile(r"^(?:my\s+|the\s+|our\s+)?(?P<name>.+?)\s+(?P<kind>list|checklist|goal)$", re.I)


def append_to_list(session, parsed: dict, c: dict) -> dict | None:  # noqa: ANN001
    """"add milk to the groceries list": the one list (or goal) whose title says so, as a step added to it.
    None when the place names no kind, or no such list: a note answers then, by its title (L-chat-730)."""
    from sqlalchemy import select

    from tessellate.ai import doc_acts
    from tessellate.core.database import Goal

    if document := doc_acts.append_by_title(session, parsed, None, c):
        return document
    named = _KIND_TAIL.match((parsed.get("about") or "").strip())
    if not named:
        return None
    kind = "goal" if named.group("kind").lower() == "goal" else "list"
    name = named.group("name").strip().lower()
    rows = [g for g in session.scalars(select(Goal).where(Goal.kind == kind)) if name in g.title.lower()]
    rows = [g for g in rows if g.title.lower() == name] or rows
    if len(rows) != 1:
        return None
    return plan(session, {"intent": "goal_step", "goal": str(rows[0].id), "step": parsed["content"]}, c)


def reminder_step(session, text: str, due_iso: str, label: str, steps: list[dict]) -> tuple[str, list[dict]]:  # noqa: ANN001
    """`remind me about <step> friday` when the words are exactly one open goal step: the label and the
    `edit_goals` step that makes the reminder and links it (L-chat-292); the given ones for an ordinary reminder."""
    from tessellate.repo import goal_reminders

    found = goal_reminders.open_step(session, text)
    if found is None:
        return label, steps
    goal, item = found
    return f"{label} ({'an item' if goal.kind == 'list' else 'a step'} of {_named(goal, 40)})", [{"name": "edit_goals", "arguments": {"action": "remind", "goal": str(goal.id), "item": item.text, "due_at": due_iso}}]
