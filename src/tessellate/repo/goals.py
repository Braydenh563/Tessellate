"""Goals and lists (Brief 98): titled sets of items that are ticked off, with their progress.

Plain verbs over `Goal` and `GoalItem`, as `repo/bookmarks.py`: flush, never commit (the route owns the
transaction), `NotFound` and `Invalid` for what cannot be. The listing, the routes and the agent tool
(`ai/tools/tool_goals.py`) all read and write through here, so a tick means the same everywhere.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session

from tessellate.core.database import Goal, GoalItem, utcnow
from tessellate.entry.manager import log_action
from tessellate.repo import Conflict, Invalid, NotFound, content, goal_links, goal_notes, goal_reminders, goal_repeat

KINDS = ("goal", "list")
MISSING = "That goal or list could not be found."
MISSING_ITEM = "That item could not be found."
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: One goal or list holds at most this many items, and the notebook this many goals, so a page stays one light request.
MAX_ITEMS = 200
MAX_GOALS = 500


def _title(value: str) -> str:
    title = " ".join(str(value or "").split())[:200]
    if not title:
        raise Invalid("Give it a title.")
    return title


def _kind(value: str) -> str:
    kind = str(value or "goal").strip().lower()
    if kind not in KINDS:
        raise Invalid("A goal or a list.")
    return kind


def _valid_date(text: str) -> bool:
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _target(value: str) -> str:
    text = str(value or "").strip()
    if text and not (_DATE.match(text) and _valid_date(text)):
        raise Invalid("Give the target date as year-month-day.")
    return text


def _text(value: str) -> str:
    text = " ".join(str(value or "").split())[:300]
    if not text:
        raise Invalid("Say what the item is.")
    return text


def _when(stamp) -> datetime | None:  # noqa: ANN001
    """A stamp `delete` wrote, read back; anything else is no stamp."""
    try:
        return datetime.fromisoformat(stamp) if stamp else None
    except (TypeError, ValueError):
        return None


def find(session: Session, goal_id: int) -> Goal | None:
    row = session.get(Goal, goal_id)
    #: One already read in this session is answered from memory, past the bin's filter.
    return row if row is not None and row.deleted_at is None else None


def get(session: Session, goal_id: int) -> Goal:
    goal = find(session, goal_id)
    if goal is None:
        raise NotFound(content.said_gone(session, "goal", goal_id, MISSING))
    return goal


def items_of(session: Session, goal_id: int) -> list[GoalItem]:
    return list(session.scalars(select(GoalItem).where(GoalItem.goal_id == goal_id).order_by(GoalItem.id)))


def where(session: Session, goal_id: int) -> dict:
    """What a step's reminder is made with, so it is in the goal's space and sealed with it. Empty for a goal in none."""
    space = get(session, goal_id).workspace_id
    return {"workspace_id": space} if space else {}


def get_item(session: Session, goal_id: int, item_id: int) -> GoalItem:
    item = session.get(GoalItem, item_id)
    if item is None or item.goal_id != goal_id:
        raise NotFound(MISSING_ITEM)
    return item


def progress(items: list[GoalItem]) -> dict:
    """`{total, done, percent}`: a goal with no items is 0 percent, not undefined."""
    total = len(items)
    done = sum(1 for item in items if item.done_at is not None)
    return {"total": total, "done": done, "percent": round(100 * done / total) if total else 0}


def shape(goal: Goal, items: list[GoalItem]) -> dict:
    steps = [{"id": i.id, "text": i.text, "done": i.done_at is not None} for i in items]
    session = object_session(goal)
    if session is not None:
        goal_reminders.due(session, steps, {i.id: i.reminder_id for i in items if i.reminder_id})
    return {
        "id": goal.id,
        "title": goal.title,
        "space": goal.workspace_id,
        "is_private": bool(goal.is_private),
        "kind": goal.kind,
        "target_date": goal.target_date,
        "done_at": goal.done_at.isoformat() if goal.done_at else None,
        "term": goal.term,
        "repeat": goal.repeat,
        "period_start": goal.period_start,
        "periods": len(goal_repeat.history_of(goal)),
        "created_at": goal.created_at.isoformat(),
        "items": steps,
        "progress": progress(items),
    }


def targeted(session: Session) -> list[tuple[Goal, dict, date]]:
    """Open goals with a target day, each with its progress and the day: what the timeline places by
    that day (L-timeline-15). A list has no target; a goal marked achieved has left the timeline."""
    rows = list(
        session.scalars(
            select(Goal).where(Goal.kind == "goal", Goal.done_at.is_(None), Goal.target_date != "").order_by(Goal.id.desc()).limit(MAX_GOALS)
        )
    )
    by_goal: dict[int, list[GoalItem]] = {row.id: [] for row in rows}
    if rows:
        for item in session.scalars(select(GoalItem).where(GoalItem.goal_id.in_(by_goal))):
            by_goal[item.goal_id].append(item)
    placed = []
    for row in rows:
        try:
            day = datetime.strptime(row.target_date, "%Y-%m-%d").date()
        except ValueError:
            continue
        placed.append((row, progress(by_goal[row.id]), day))
    return placed


def page(session: Session, kind: str | None = None, state: str = "open", limit: int = MAX_GOALS, term: str | None = None) -> dict:
    """`{goals, counts, finished}`: every goal or list of a `kind` (both when None) and `term` ("none" for no term), `open`,
    `done` (achieved) or `all`, newest first, each with its items and progress. `counts` is per kind over the open
    ones, `finished` how many
    are achieved. A repeating list whose period has ended rolls over first (L-chat-303), so the caller commits."""
    goal_repeat.roll(session)
    query = select(Goal).order_by(Goal.id.desc()).limit(min(limit, MAX_GOALS))
    if kind:
        query = query.where(Goal.kind == _kind(kind))
    if term:
        query = query.where(Goal.term == ("" if term == "none" else goal_repeat.check_term(term)))
    if state == "open":
        query = query.where(Goal.done_at.is_(None))
    elif state == "done":
        query = query.where(Goal.done_at.is_not(None))
    rows = list(session.scalars(query))
    by_goal: dict[int, list[GoalItem]] = {row.id: [] for row in rows}
    if rows:
        for item in session.scalars(select(GoalItem).where(GoalItem.goal_id.in_(by_goal)).order_by(GoalItem.id)):
            by_goal[item.goal_id].append(item)
    counts = dict.fromkeys(KINDS, 0)
    for k, n in session.execute(select(Goal.kind, func.count(Goal.id)).where(Goal.done_at.is_(None)).group_by(Goal.kind)):
        counts[k] = n
    finished = session.scalar(select(func.count(Goal.id)).where(Goal.done_at.is_not(None))) or 0
    noted = goal_notes.by_goal(session, list(by_goal))
    linked = goal_links.by_goal(session, list(by_goal), noted)
    shown = [
        {**shape(row, by_goal[row.id]), "notes": noted.get(row.id, []), "linked": linked.get(row.id, [])}
        for row in rows
    ]
    return {"goals": shown, "counts": counts, "finished": finished}


#: `create`'s space when the caller names none: the one the request is in.
HERE = object()


def _space(session: Session, space: object) -> str | None:
    if space is HERE:
        current = session.info.get("workspace_id")
        return current if current and current != "all" else None
    return space or None


def create(session: Session, title: str, kind: str = "goal", target_date: str = "", items: list[dict] | None = None, term: str = "", repeat: str = "",
           period_start: str = "", history: list | None = None, restore: dict | None = None, space: object = HERE) -> Goal:
    """A goal or list with its items. `items` is `[{text, done}]`. An Undo of a delete passes `delete`'s answer back (the period and
    history, the items' own ids, and `restore`: `{id, done_at, created_at, links}`), so it returns as it was, in its old place."""
    if (session.scalar(select(func.count(Goal.id))) or 0) >= MAX_GOALS:
        raise Invalid("There are too many goals and lists. Delete some first.")
    back = restore or {}
    #: Still in the bin, it is there whole: taken out, never made a second time. Sent with other words than it went in with
    #: (the Undo of one a backup had put back), it gets those: its steps and links are made again under it.
    if back.get("id") and content.in_bin(session, "goal", back["id"]):
        goal = content.restore(session, "goal", back["id"])[0]
        sent = [(row.get("text", "").strip(), bool(row.get("done"))) for row in items or []]
        if (goal.title, [(i.text, i.done_at is not None) for i in items_of(session, goal.id)]) == (_title(title), sent):
            return goal
        update(session, goal.id, title, kind, target_date, bool(back.get("done_at")), term)
        session.execute(sa_delete(GoalItem).where(GoalItem.goal_id == goal.id))
        goal_links.drop_goal(session, goal.id)
        return _fill(session, goal, items, repeat, period_start, history, back)
    #: Goal ids are never handed out twice (`PermanentIds`), so the old one is free unless this Undo already ran.
    old = back.get("id") if back.get("id") and not _taken(session, Goal, back["id"]) else None
    goal = Goal(id=old, title=_title(title), kind=_kind(kind), target_date=_target(target_date), term=goal_repeat.check_term(term), 
                workspace_id=_space(session, space), is_private=bool(back.get("is_private")),
                done_at=_when(back.get("done_at")), created_at=_when(back.get("created_at")))
    session.add(goal)
    session.flush()
    return _fill(session, goal, items, repeat, period_start, history, back)


def _fill(session: Session, goal: Goal, items: list[dict] | None, repeat: str, period_start: str, history: list | None, back: dict) -> Goal:
    """What hangs from a goal just made, or emptied: its rhythm, its steps under the ids they had, and its links."""
    goal_repeat.set_repeat(goal, goal_repeat.check_repeat(repeat))
    goal_repeat.restore(goal, period_start, history)
    item_ids = {}
    for row in (items or [])[:MAX_ITEMS]:
        item = add_item(session, goal, row.get("text", ""), bool(row.get("done")), row.get("id"))
        item.done_at = _when(row.get("done_at")) or item.done_at
        item.reminder_id = row.get("reminder_id")
        item_ids[row.get("id")] = item.id
    goal_links.relink(session, goal.id, back.get("links") or [], item_ids)
    session.flush()
    return goal


def update(session: Session, goal_id: int, title: str | None = None, kind: str | None = None, target_date: str | None = None, done: bool | None = None,
           term: str | None = None, repeat: str | None = None) -> Goal:
    goal = get(session, goal_id)
    if title is not None:
        goal.title = _title(title)
    if kind is not None:
        goal.kind = _kind(kind)
    if target_date is not None:
        goal.target_date = _target(target_date)
    if term is not None:
        goal.term = goal_repeat.check_term(term)
    if goal.kind != "list" and repeat is None and goal.repeat:
        repeat = ""
    if repeat is not None:
        goal_repeat.set_repeat(goal, goal_repeat.check_repeat(repeat))
    if done is not None:
        before = goal.done_at
        goal.done_at = (before or utcnow()) if done else None
        goal_reminders.goal_finished(session, goal, before)
    session.flush()
    return goal


def whole(session: Session, goal: Goal) -> dict:
    """All of it, for `create` to make it again: a delete's Undo, and one taken out of a backup."""
    items = items_of(session, goal.id)
    steps = [{"id": i.id, "text": i.text, "done": i.done_at is not None, "done_at": i.done_at.isoformat() if i.done_at else None, "reminder_id": i.reminder_id} for i in items]
    return {**shape(goal, items), "items": steps, "history": goal_repeat.history_of(goal), "links": goal_links.links_of(session, goal.id)}


def delete(session: Session, goal_id: int) -> dict:
    """To the recycle bin with its steps and its links; the answer is the whole thing as it was."""
    goal = get(session, goal_id)
    before = whole(session, goal)
    goal.deleted_at = utcnow()
    log_action(session, "deleted", "goal", goal.id)
    session.flush()
    return {**before, "reminders": goal_reminders.goal_binned(session, goal)}


def restore(session: Session, goal: Goal) -> None:
    goal_reminders.goal_restored(session, goal, goal.deleted_at)
    goal.deleted_at = None
    log_action(session, "restored", "goal", goal.id)
    session.flush()


content.GOALS.own_restore = restore


def purge(session: Session, goal: Goal) -> None:
    """A binned goal or list for good, with its steps and its links (what they point to stays)."""
    if goal.deleted_at is None:
        raise Conflict(f"Only a {goal.kind} in the bin can be deleted for good.")
    log_action(session, "purged", "goal", goal.id)
    session.execute(sa_delete(GoalItem).where(GoalItem.goal_id == goal.id))
    goal_links.drop_goal(session, goal.id)
    session.delete(goal)
    session.flush()


def _taken(session: Session, model: type, row_id: int) -> bool:
    """Whether any row has this id, one this request may not see included: a clash that reached the table
    answered 500, which told that a hidden goal or step had it. Off the table, which no filter narrows."""
    table = model.__table__
    return session.connection().execute(select(table.c.id).where(table.c.id == row_id)).first() is not None


def add_item(session: Session, goal: Goal, text: str, done: bool = False, item_id: int | None = None) -> GoalItem:
    """`item_id` is a deleted step's own id, given back by Undo; one in use since is not taken."""
    if (session.scalar(select(func.count(GoalItem.id)).where(GoalItem.goal_id == goal.id)) or 0) >= MAX_ITEMS:
        raise Invalid(f"A goal or list holds at most {MAX_ITEMS} items.")
    if item_id is not None and _taken(session, GoalItem, item_id):
        item_id = None
    item = GoalItem(id=item_id, goal_id=goal.id, text=_text(text), done_at=utcnow() if done else None)
    session.add(item)
    session.flush()
    return item


def update_item(session: Session, goal_id: int, item_id: int, text: str | None = None, done: bool | None = None) -> GoalItem:
    goal_repeat.roll(session, goal_id)
    item = get_item(session, goal_id, item_id)
    if text is not None:
        old, item.text = item.text, _text(text)
        goal_reminders.renamed(session, item, old)
    if done is not None:
        item.done_at = (item.done_at or utcnow()) if done else None
        goal_reminders.follow(session, item, done)
    session.flush()
    return item


def delete_item(session: Session, goal_id: int, item_id: int) -> dict:
    item = get_item(session, goal_id, item_id)
    links = [row for row in goal_links.links_of(session, goal_id) if row["item_id"] == item_id]
    gone = {"id": item.id, "text": item.text, "done": item.done_at is not None, "links": links, "reminder_id": goal_reminders.taken_off(session, item)}
    goal_links.drop_item(session, goal_id, item_id)
    session.delete(item)
    session.flush()
    return gone


def find_by_words(session: Session, ref) -> Goal:  # noqa: ANN001
    """A goal or list by id, or by the words of its title (the one it names, never a guess between two)."""
    text = str(ref or "").strip()
    if not text:
        raise Invalid("Say which goal or list: its id, or words from its title.")
    if text.isdigit() and (row := find(session, int(text))) is not None:
        return row
    rows = [g for g in session.scalars(select(Goal).order_by(Goal.id.desc())) if text.lower() in g.title.lower()]
    rows = [g for g in rows if g.title.lower() == text.lower()] or rows
    if len(rows) != 1:
        raise Invalid(f"No goal or list matches “{text}”." if not rows else f"{len(rows)} match “{text}”: " + "; ".join(f"{g.id} {g.title[:40]}" for g in rows[:5]))
    return rows[0]
