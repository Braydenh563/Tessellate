"""`list_goals` and `edit_goals`: the goals and lists surface for the agent (Brief 98). Both go through
`repo/goals.py`, as the Goals tab does, so a tick said in Chat and a tick pressed there are one write; each
edit carries the Undo that puts the earlier state back."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai.tools._common import ToolError, ToolSpec
from tessellate.repo import goals
from tessellate.repo.goals import Invalid

ACTIONS = ("make_goal", "make_list", "add", "tick", "untick", "remove", "finish", "reopen", "delete", "remind", "unremind", "link_note", "unlink_note", "set_term", "set_repeat", "rename")


def _list_goals(session: Session, args: dict) -> dict:
    page = goals.page(session, None, "open")
    return {
        "goals": [
            {"id": g["id"], "title": g["title"], "kind": g["kind"], "target": g["target_date"], "term": g["term"], "repeat": g["repeat"], "progress": f"{g['progress']['done']}/{g['progress']['total']}",
             "items": [("x " if i["done"] else "- ") + i["text"] for i in g["items"]]}
            for g in page["goals"]
        ],
        "counts": page["counts"],
    }


def _undo(**arguments) -> dict:  # noqa: ANN003
    return {"tool": "edit_goals", "arguments": arguments}


def _item_by_words(session: Session, goal, ref) -> object:  # noqa: ANN001
    text = str(ref or "").strip().lower()
    if not text:
        raise ToolError("item is the words of the line")
    items = goals.items_of(session, goal.id)
    hits = [i for i in items if text == i.text.lower()] or [i for i in items if text in i.text.lower()]
    if len(hits) != 1:
        raise ToolError(f"No line of “{goal.title[:40]}” matches “{text}”" if not hits else f"{len(hits)} lines match “{text}”: " + "; ".join(i.text[:40] for i in hits[:5]))
    return hits[0]


def _create(session: Session, action: str, args: dict) -> dict:
    """`goal` is the new title; a goal may say its target day, a list's lines come as `items`."""
    kind = action.removeprefix("make_")
    lines = [{"text": t} if isinstance(t, str) else t for t in args.get("items") or [] if isinstance(t, (str, dict))]
    made = goals.create(session, str(args.get("goal") or ""), kind, str(args.get("target_date") or ""), lines, str(args.get("term") or ""), str(args.get("repeat") or ""),
                        str(args.get("period_start") or ""), args.get("history") if isinstance(args.get("history"), list) else None,
                        #: Only `delete`'s own Undo carries it: not in the schema, so it costs no prompt.
                        restore=args.get("restore") if isinstance(args.get("restore"), dict) else None)
    session.commit()
    return {"id": made.id, "label": f"ph:target Made the {kind} “{made.title[:50]}”", "undo": _undo(action="delete", goal=str(made.id))}


def _remind(session: Session, goal, item, action: str, args: dict) -> dict:  # noqa: ANN001
    """A step with a day is a reminder (L-chat-292): the step keeps its id, so ticking the reminder ticks the step."""
    from tessellate.ai.tools.tool_write import _set_reminder
    from tessellate.core.database import Reminder

    if action == "unremind":
        if item.reminder_id and (row := session.get(Reminder, item.reminder_id)) is not None:
            session.delete(row)
        item.reminder_id = None
        session.commit()
        return {"id": goal.id, "label": f"ph:bell-slash Took the reminder off “{item.text[:50]}”"}
    made = _set_reminder(session, {"text": item.text, "due_at": args.get("due_at"), "when": args.get("when")}, space=goal.workspace_id)
    item.reminder_id = made["id"]
    session.commit()
    return {**made, "goal": goal.id, "label": f"ph:bell Set a reminder for “{item.text[:50]}” on “{goal.title[:50]}”: {made['due']}", "undo": _undo(action="unremind", goal=str(goal.id), item=item.text)}


def _link_said(word: str, at: str, on: bool, changed: bool) -> str:
    if not changed:
        return f"The {word} was {'already' if on else 'not'} linked to {at}"
    return f"ph:link Linked the {word} to {at}" if on else f"ph:link Unlinked the {word} from {at}"


def _thing_link(session: Session, goal, action: str, args: dict) -> dict:  # noqa: ANN001
    """Link a note, or the thing of `kind` whose id `note_id` is, to the goal or to one step (`item`), or take it off
    (L-chat-279, L-general-5404); a private one is refused."""
    from tessellate.repo import NotFound, goal_links

    kind = str(args.get("kind") or "note").strip().lower()
    if kind not in goal_links.KINDS:
        raise ToolError("kind is one of: " + ", ".join(goal_links.KINDS))
    ref = int(args.get("note_id") or 0)
    item = _item_by_words(session, goal, args["item"]) if args.get("item") else None
    on, at_item = action == "link_note", item.id if item else None
    try:
        changed = (goal_links.link if on else goal_links.unlink)(session, goal.id, kind, ref, at_item)
    except NotFound as exc:
        raise ToolError(f"No such {kind} to link") from exc
    session.commit()
    label = _link_said("mind map" if kind == "map" else kind, f"“{item.text[:50]}” on “{goal.title[:50]}”" if item else f"“{goal.title[:50]}”", on, changed)
    undo = {"goal": str(goal.id), "note_id": ref, **({} if kind == "note" else {"kind": kind}), **({"item": item.text} if item else {})}
    return {"id": goal.id, "changed": changed, "label": label, "undo": _undo(action="unlink_note" if on else "link_note", **undo)}


def _setting(session: Session, goal, action: str, args: dict) -> dict:  # noqa: ANN001
    """`set_term` (short, medium, long, someday or empty) and `set_repeat` (daily, weekly, monthly or empty, a list only)."""
    field = action.removeprefix("set_")
    before = getattr(goal, field)
    goals.update(session, goal.id, **{field: str(args.get("value") or "")})
    session.commit()
    now = getattr(goal, field)
    label = f"ph:repeat Set “{goal.title[:50]}” to repeat {now}" if field == "repeat" and now else f"ph:repeat Stopped “{goal.title[:50]}” repeating" if field == "repeat" else f"ph:flag Set the term of “{goal.title[:50]}” to {now or 'none'}"
    return {"id": goal.id, field: now, "label": label, "undo": _undo(action=action, goal=str(goal.id), value=before)}


def _item_change(session: Session, goal, action: str, args: dict) -> dict:
    if action == "add":
        text = str(args.get("item") or "").strip()
        added = goals.add_item(session, goal, text)
        session.commit()
        return {"id": goal.id, "label": f"ph:plus Added “{added.text[:50]}” to “{goal.title[:50]}”", "undo": _undo(action="remove", goal=str(goal.id), item=added.text)}
    item = _item_by_words(session, goal, args.get("item"))
    if action in ("remind", "unremind"):
        return _remind(session, goal, item, action, args)
    if action == "remove":
        goals.delete_item(session, goal.id, item.id)
        session.commit()
        return {"id": goal.id, "label": f"ph:minus Took “{item.text[:50]}” off “{goal.title[:50]}”", "undo": _undo(action="add", goal=str(goal.id), item=item.text)}
    ticked = action == "tick"
    goals.update_item(session, goal.id, item.id, done=ticked)
    session.commit()
    verb = "Ticked off" if ticked else "Unticked"
    return {"id": goal.id, "item": item.id, "done": ticked, "label": f"ph:check-square {verb} “{item.text[:50]}” on “{goal.title[:50]}”", "undo": _undo(action="untick" if ticked else "tick", goal=str(goal.id), item=item.text)}


def _edit_goals(session: Session, args: dict) -> dict:
    action = str(args.get("action") or "").strip().lower()
    if action not in ACTIONS:
        raise ToolError("action is one of: " + ", ".join(ACTIONS))
    try:
        if action.startswith("make_"):
            return _create(session, action, args)
        goal = goals.find_by_words(session, args.get("goal"))
        if action in ("finish", "reopen"):
            goals.update(session, goal.id, done=action == "finish")
            session.commit()
            return {"id": goal.id, "done": action == "finish", "label": f"ph:flag-checkered {'Finished' if action == 'finish' else 'Reopened'} “{goal.title[:50]}”", "undo": _undo(action="reopen" if action == "finish" else "finish", goal=str(goal.id))}
        if action == "delete":
            gone = goals.delete(session, goal.id)
            session.commit()
            back = {key: gone[key] for key in ("id", "done_at", "created_at", "links")}
            return {"id": goal.id, "deleted": True, "label": f"ph:trash Deleted the {gone['kind']} “{gone['title'][:50]}”", "undo": _undo(action="make_" + gone["kind"], goal=gone["title"], target_date=gone["target_date"], items=gone["items"],
                                                                                                                                      term=gone["term"], repeat=gone["repeat"], period_start=gone["period_start"], history=gone["history"], restore=back)}
        if action == "rename":
            before = goal.title
            goals.update(session, goal.id, title=str(args.get("value") or ""))
            session.commit()
            return {"id": goal.id, "label": f"ph:pencil Renamed the {goal.kind} “{before[:50]}” to “{goal.title[:50]}”", "undo": _undo(action="rename", goal=str(goal.id), value=before)}
        if action in ("set_term", "set_repeat"):
            return _setting(session, goal, action, args)
        if action in ("link_note", "unlink_note"):
            return _thing_link(session, goal, action, args)
        return _item_change(session, goal, action, args)
    except Invalid as exc:
        raise ToolError(str(exc.detail)) from exc


LIST_GOALS = ToolSpec(
    "list_goals",
    "Goals and lists with progress.",
    {"type": "object", "properties": {}},
    _list_goals,
)

EDIT_GOALS = ToolSpec(
    "edit_goals",
    "Make or change a goal or list and its items.",
    {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)},
            "goal": {"type": "string"},
            "item": {"type": "string"},
            "items": {"type": "array", "items": {"type": ["string", "object"]}},
            "term": {"type": "string"},
            "repeat": {"type": "string"},
            "period_start": {"type": "string"},
            "history": {"type": "array", "items": {"type": "object"}},
            "when": {"type": "string"},
            "note_id": {"type": "integer"},
            "kind": {"type": "string", "description": "note_id's kind, if not a note"},
            "value": {"type": "string"},
        },
        "required": ["action", "goal"],
    },
    _edit_goals,
)
