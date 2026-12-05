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

import re

from tessellate.core.lazyre import lazy_compile

INTENTS = frozenset({"make_goal", "goal_step", "goal_tick", "goal_finish", "goal_delete"})

_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*"
_Q = "[“\"]?"
_QE = "[”\"]?"
_G = r"(?:my\s+|the\s+)?(?P<g>.+?)\s+goal"
_MAKE = lazy_compile(
    rf"{_LEAD}(?:make|create|start|set up)\s+(?:me\s+)?(?:a\s+|an\s+)?(?:new\s+)?goal\s+(?:called|named)\s+{_Q}(?P<name>.+?){_QE}"
    r"(?:\s+(?:with|having)\s+(?:the\s+)?(?:steps?|items?|tasks?)\s+(?P<steps>.+?))?\W*$", re.I)
_ADD = lazy_compile(rf"{_LEAD}add\s+(?:a\s+|the\s+)?(?:(?:step|item)\s+)?(?:called\s+)?{_Q}(?P<step>.+?){_QE}\s+(?:to|onto|on)\s+{_G}\W*$", re.I)
_TICK = lazy_compile(
    rf"{_LEAD}(?P<verb>tick(?:\s+off)?|check\s+off|cross\s+off|untick|un-tick|uncheck)\s+(?:the\s+)?(?:step\s+)?{_Q}(?P<step>.+?){_QE}\s+(?:on|in|from|of|for)\s+{_G}\W*$", re.I)
_MARK = lazy_compile(rf"{_LEAD}mark\s+(?:the\s+)?(?:step\s+)?{_Q}(?P<step>.+?){_QE}\s+(?:as\s+)?(?P<state>done|complete|finished|not done)\s+(?:on|in|for)\s+{_G}\W*$", re.I)
_FINISH = lazy_compile(rf"{_LEAD}(?P<verb>finish|reopen|re-open)\s+{_G}\W*$", re.I)
_FINISH_MARK = lazy_compile(rf"{_LEAD}mark\s+{_G}\s+(?:as\s+)?(?P<state>done|complete|finished)\W*$", re.I)
_DELETE = lazy_compile(rf"{_LEAD}(?:delete|remove|bin|get rid of)\s+{_G}\W*$", re.I)


def _steps(text: str) -> list[str]:
    parts = re.split(r"\s*(?:,|;|\band\b)\s*", text or "", flags=re.I)
    return [p.strip(" .“”\"") for p in parts if p.strip(" .“”\"")][:20]


def read(text: str) -> dict | None:
    """The goal act `text` is, or None."""
    said = " ".join((text or "").split())
    if found := _MAKE.match(said):
        return {"intent": "make_goal", "name": found.group("name").strip()[:120], "steps": _steps(found.group("steps") or "")}
    if found := _ADD.match(said):
        return {"intent": "goal_step", "goal": found.group("g").strip(), "step": found.group("step").strip()}
    if found := _TICK.match(said):
        return {"intent": "goal_tick", "goal": found.group("g").strip(), "step": found.group("step").strip(), "done": not found.group("verb").lower().startswith(("un", "uncheck"))}
    if found := _MARK.match(said):
        return {"intent": "goal_tick", "goal": found.group("g").strip(), "step": found.group("step").strip(), "done": found.group("state").lower() != "not done"}
    if found := _FINISH_MARK.match(said):
        return {"intent": "goal_finish", "goal": found.group("g").strip(), "done": True}
    if found := _FINISH.match(said):
        return {"intent": "goal_finish", "goal": found.group("g").strip(), "done": found.group("verb").lower() == "finish"}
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


def _step_of(session, goal, words: str):  # noqa: ANN001, ANN202
    from tessellate.repo import goals

    want = words.lower().strip()
    items = goals.items_of(session, goal.id)
    hits = [i for i in items if want == i.text.lower()] or [i for i in items if want in i.text.lower()]
    if len(hits) == 1:
        return hits[0], None
    if not hits:
        return None, {"line": f"The goal “{goal.title[:50]}” has no step like “{words[:50]}”."}
    return None, {"line": f"{len(hits)} steps of “{goal.title[:50]}” match “{words[:50]}”: " + "; ".join(i.text[:40] for i in hits[:5]) + ". Say more of the words."}


def _card(c: dict, label: str, arguments: dict) -> dict:
    return {"line": c["confirm"](label), "card": c["card"](label, [{"name": "edit_goals", "arguments": arguments}])}


def _plan_make(parsed: dict, c: dict) -> dict:
    steps = parsed["steps"]
    label = f"Make the goal “{parsed['name']}”" + (f" with {len(steps)} step{'' if len(steps) == 1 else 's'}: {', '.join(steps)}" if steps else "")
    return _card(c, label, {"action": "make_goal", "goal": parsed["name"], "items": steps})


def _plan_finish(goal, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    title = goal.title[:50]
    if parsed["done"] == bool(goal.done_at):
        return {"line": f"The goal “{title}” is {'finished' if goal.done_at else 'open'} already."}
    return _card(c, f"{'Finish' if parsed['done'] else 'Reopen'} the goal “{title}”", {"action": "finish" if parsed["done"] else "reopen", "goal": str(goal.id)})


def _plan_tick(session, goal, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    item, refusal = _step_of(session, goal, parsed["step"])
    if refusal:
        return refusal
    title = goal.title[:50]
    if parsed["done"] == bool(item.done_at):
        return {"line": f"“{item.text[:50]}” is {'ticked' if item.done_at else 'not ticked'} already on “{title}”."}
    return _card(c, f"{'Tick off' if parsed['done'] else 'Untick'} “{item.text[:50]}” on the goal “{title}”", {"action": "tick" if parsed["done"] else "untick", "goal": str(goal.id), "item": item.text})


def plan(session, parsed: dict, c: dict) -> dict:  # noqa: ANN001
    """The line and card for one of `INTENTS`. `c` is `commands`' lending."""
    intent = parsed["intent"]
    if intent == "make_goal":
        return _plan_make(parsed, c)
    goal, refusal = _goal(session, parsed["goal"])
    if refusal:
        return refusal
    title = goal.title[:50]
    if intent == "goal_step":
        return _card(c, f"Add “{parsed['step'][:50]}” to the goal “{title}”", {"action": "add", "goal": str(goal.id), "item": parsed["step"]})
    if intent == "goal_finish":
        return _plan_finish(goal, parsed, c)
    if intent == "goal_delete":
        return _card(c, f"Delete the goal “{title}”", {"action": "delete", "goal": str(goal.id)})
    return _plan_tick(session, goal, parsed, c)


def reminder_step(session, text: str, due_iso: str, label: str) -> tuple[str, list[dict]] | None:  # noqa: ANN001
    """`remind me about <step> friday` when the words are exactly one open goal step: the label and the
    `edit_goals` step that makes the reminder and links it (L-chat-292), or None for an ordinary reminder."""
    from tessellate.repo import goal_reminders

    found = goal_reminders.open_step(session, text)
    if found is None:
        return None
    goal, item = found
    return f"{label} (a step of the goal “{goal.title[:40]}”)", [{"name": "edit_goals", "arguments": {"action": "remind", "goal": str(goal.id), "item": item.text, "due_at": due_iso}}]
