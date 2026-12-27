"""Goals and lists as `sync_rows` carries them (L-general-3191): the goal, its steps with their reminders and notes, and
a repeating list's past periods. A link to a private note stays home; the rest of the goal travels."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import Goal, GoalItem
from tessellate.entry import sync_named
from tessellate.entry.sync_facts import iso, when
from tessellate.entry.sync_rows import Kind
from tessellate.repo import goal_notes, goal_repeat, goals

#: Notes on one goal or step: more than anybody links by hand.
_MOST_NOTES = 200


def _steps(line: dict) -> list[dict]:
    items = line.get("items")
    return [x for x in (items if isinstance(items, list) else []) if isinstance(x, dict) and str(x.get("text") or "").strip()][:goals.MAX_ITEMS]


class Goals(Kind):
    name = "goal"
    said = "goal"
    model = Goal
    #: One in the bin travels as binned; the log tells of one deleted for good.
    binned = False
    owns = ()

    def changed(self, row: Goal) -> Any:
        return row.updated_at

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        return {i: None for i in session.scalars(select(Goal.id).where(Goal.is_private.is_(True)))}

    def record(self, row: Goal) -> dict[str, Any]:
        return {"title": row.title, "kind": row.kind or "goal", "target_date": row.target_date or "", "done_at": iso(row.done_at),
                "term": row.term or "", "repeat": row.repeat or "", "period_start": row.period_start or "", "history": goal_repeat.history_of(row),
                "deleted_at": iso(row.deleted_at)}

    def whole(self, session: Session, names: Any, row: Goal) -> dict[str, Any]:
        links = goal_notes.links_of(session, row.id)

        def notes(item_id: int | None) -> list[str]:
            return sorted(sync_named.sids(session, names, "note", [x["entry_id"] for x in links if x["item_id"] == item_id]))

        return {**self.record(row), "notes": notes(None), "items": [
            {"text": x.text, "done_at": iso(x.done_at), "reminder": sync_named.sid(session, names, "reminder", x.reminder_id) or "", "notes": notes(x.id)}
            for x in goals.items_of(session, row.id)]}

    def values(self, line: dict) -> dict[str, Any]:
        kind, repeat = goals._kind(line.get("kind")), goal_repeat.check_repeat(line.get("repeat"))
        past = Goal(repeat=repeat if kind == "list" else "", period_start="", history="")
        goal_repeat.restore(past, str(line.get("period_start") or ""), line["history"] if isinstance(line.get("history"), list) else None)
        return {"title": goals._title(line.get("title")), "kind": kind, "target_date": goals._target(line.get("target_date")),
                "done_at": clock.naive_utc(when(line.get("done_at"))), "term": goal_repeat.check_term(line.get("term")),
                "repeat": past.repeat, "period_start": past.period_start, "history": past.history,
                "deleted_at": clock.naive_utc(when(line.get("deleted_at")))}

    def arrive(self, session: Session, names: Any, row: Goal, line: dict) -> None:
        """Its steps in their order, each with what it says; the links the other computer was never told of stay."""
        old, steps, links = goals.items_of(session, row.id), _steps(line), goal_notes.links_of(session, row.id)
        hidden = [x for x in links if sync_named.sid(session, names, "note", x["entry_id"]) is None]
        texts = {x.id: x.text for x in old}
        kept = {x.text: x.reminder_id for x in old if sync_named.untold(session, names, "reminder", [x.reminder_id])}
        goal_notes.drop_goal(session, row.id)
        self._link(session, names, row.id, None, line.get("notes"), [x["entry_id"] for x in hidden if x["item_id"] is None])
        for at, step in enumerate(steps):
            item = old[at] if at < len(old) else GoalItem(goal_id=row.id)
            item.text = goals._text(step["text"])
            item.done_at = clock.naive_utc(when(step.get("done_at")))
            item.reminder_id = sync_named.local(session, names, "reminder", step.get("reminder")) or kept.get(item.text)
            session.add(item)
            session.flush()
            self._link(session, names, row.id, item.id, step.get("notes"),
                       [x["entry_id"] for x in hidden if texts.get(x["item_id"]) == item.text])
        for gone in old[len(steps):]:
            session.delete(gone)

    @staticmethod
    def _link(session: Session, names: Any, goal_id: int, item_id: int | None, notes: object, hidden: list[int]) -> None:  # noqa: PLR0913
        for entry_id in dict.fromkeys([*sync_named.locals_(session, names, "note", notes, _MOST_NOTES), *hidden]):
            goal_notes.link(session, goal_id, entry_id, item_id)

    def spare(self, names: Any, mine: dict, theirs: dict) -> dict[str, Any] | None:
        """A goal of its own, when a step here is not among theirs. Its reminders stay with the one that won."""
        if {x["text"] for x in mine["items"]} <= {str(x["text"]).strip() for x in _steps(theirs)}:
            return None
        return {**mine, "items": [{**x, "reminder": ""} for x in mine["items"]]}

    def words(self, row: Goal) -> str:
        return row.title[:80]

    def remove(self, session: Session, names: Any, row: Goal, private: bool) -> bool:
        if row.deleted_at is None:
            goals.delete(session, row.id)
        goals.purge(session, row)
        return True

    def end(self, session: Session, names: Any, row: Goal) -> bool:
        """To the bin here; one already there goes for good, as it did on the other computer."""
        if row.deleted_at is None:
            goals.delete(session, row.id)
        else:
            goals.purge(session, row)
        return True
