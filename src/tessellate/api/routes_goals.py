"""Goals and lists (Brief 98): `GET /goals`, create, change, delete, and their items. The shape is
`repo/goals.py`'s; nothing here needs the AI. The Goals sub-tab of Notes (`goals-view.js`) and the
`edit_goals` agent tool read and write the same rows."""

from __future__ import annotations

from typing import Literal

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import promises_read
from tessellate.api import bounds
from tessellate.core import clock, config, deps
from tessellate.core.deps import get_session
from tessellate.entry import kept_bin
from tessellate.repo import NotFound, goal_reminders, goal_repeat, goals
from tessellate.repo import reminders as reminder_repo

router = APIRouter(prefix="/goals", tags=["goals"])


class ItemIn(BaseModel):
    text: str = Field(max_length=300)
    done: bool = False


class ItemCreate(ItemIn):
    #: Undo's door: the id of the step just deleted, so it comes back in its place.
    id: int | None = Field(default=None, ge=1)


class ItemRestore(ItemCreate):
    done_at: str | None = Field(default=None, max_length=40)
    reminder_id: int | None = Field(default=None, ge=1)


class LinkIn(BaseModel):
    entry_id: int = Field(ge=1)
    item_id: int | None = Field(default=None, ge=1)


class GoalCreate(BaseModel):
    title: str = Field(max_length=200)
    kind: Literal["goal", "list"] = "goal"
    target_date: str = Field(default="", max_length=10)
    items: list[ItemRestore] = Field(default_factory=list, max_length=goals.MAX_ITEMS)
    term: str = Field(default="", max_length=16)
    repeat: str = Field(default="", max_length=8)
    period_start: str = Field(default="", max_length=10)
    history: list[dict] = Field(default_factory=list, max_length=goal_repeat.MAX_HISTORY)
    #: With `history` and the items' ids, Undo's door: a deleted goal's answer posted back, its place and note links kept.
    id: int | None = Field(default=None, ge=1)
    done_at: str | None = Field(default=None, max_length=40)
    created_at: str | None = Field(default=None, max_length=40)
    links: list[LinkIn] = Field(default_factory=list, max_length=1000)


class GoalUpdate(BaseModel):
    title: bounds.name_of(200) | None = None
    kind: Literal["goal", "list"] | None = None
    target_date: str | None = Field(default=None, max_length=10)
    done: bool | None = None
    term: str | None = Field(default=None, max_length=16)
    repeat: str | None = Field(default=None, max_length=8)


class ItemUpdate(BaseModel):
    text: bounds.name_of(300) | None = None
    done: bool | None = None


def _out(session: Session, goal) -> dict:
    return goals.shape(goal, goals.items_of(session, goal.id))


@router.get("")
def list_goals(
    kind: Literal["goal", "list"] | None = None,
    state: Literal["open", "done", "all"] = Query(default="open"),
    term: str | None = Query(default=None, max_length=16),
    limit: int = Query(default=goals.MAX_GOALS, ge=1, le=goals.MAX_GOALS),
    session: Session = Depends(get_session),
) -> dict:
    """`{goals, counts}`: each with its items and `progress` (`total`, `done`, `percent`), newest `limit` first."""
    body = goals.page(session, kind, state, limit, term)
    session.commit()  # a repeating list that rolled over is saved
    for goal in body["goals"]:
        _days_in_words(session, goal)
    return body


def _day(words: str, made: str) -> str | None:
    """"by 30 april" in a name or a step, read on the day the goal was made, as the task box reads it."""
    zone = config.user_now(deps.get_config()).tzinfo
    day = promises_read.timed(words, clock.aware_utc(datetime.fromisoformat(made)).astimezone(zone))[1]
    return day.isoformat() if day else None


def _days_in_words(session: Session, goal: dict) -> None:
    """The days the words name and nothing holds yet (L-general-4705): `title_day` for a goal with no target day,
    `day` for an open step with no reminder. The card offers each as a chip."""
    if goal["kind"] != "goal" or goal["done_at"]:
        return
    if not goal["target_date"] and (day := _day(goal["title"], goal["created_at"])):
        goal["title_day"] = day
    for item in goal["items"]:
        if item["done"] or not (day := _day(item["text"], goal["created_at"])):
            continue
        if not goal_reminders.has_reminder(session, item["id"]):
            item["day"] = day


class RemindIn(BaseModel):
    due_at: datetime


@router.post("/{goal_id}/items/{item_id}/remind", status_code=201)
def remind_step(goal_id: int, item_id: int, body: RemindIn, session: Session = Depends(get_session)) -> dict:
    """A reminder for a step, linked to it, so that ticking either ticks the other (L-chat-292)."""
    item = next((i for i in goals.items_of(session, goals.get(session, goal_id).id) if i.id == item_id), None)
    if item is None:
        raise NotFound("That step could not be found.")
    made = reminder_repo.create(session, text=item.text, due_at=clock.aware_utc(body.due_at).astimezone(timezone.utc))
    item.reminder_id = made.id
    session.commit()
    return {"id": made.id}


@router.get("/{goal_id}/history")
def goal_history(goal_id: int, session: Session = Depends(get_session)) -> dict:
    """A repeating list's past periods, newest first: `{id, title, repeat, periods: [{start, done, total, items}]}`."""
    goal = goals.get(session, goal_id)
    return {"id": goal.id, "title": goal.title, "repeat": goal.repeat, "periods": list(reversed(goal_repeat.history_of(goal)))}


@router.post("", status_code=201)
def create_goal(body: GoalCreate, session: Session = Depends(get_session)) -> dict:
    goal = goals.create(session, body.title, body.kind, body.target_date, [i.model_dump() for i in body.items], body.term, body.repeat, body.period_start, body.history,
                        restore=body.model_dump(include={"id", "done_at", "created_at", "links"}))
    session.commit()
    return _out(session, goal)


@router.patch("/{goal_id}")
def update_goal(goal_id: int, body: GoalUpdate, session: Session = Depends(get_session)) -> dict:
    goal = goals.update(session, goal_id, **body.model_dump())
    session.commit()
    return _out(session, goal)


@router.delete("/{goal_id}")
def delete_goal(goal_id: int, session: Session = Depends(get_session)) -> dict:
    """To the recycle bin with its steps; the answer is the goal as it was."""
    gone = goals.delete(session, goal_id)
    session.commit()
    return gone


@router.delete("/{goal_id}/purge")
def purge_goal(goal_id: int, session: Session = Depends(get_session)) -> dict:
    """For good; only one in the bin."""
    return kept_bin.purge_by_id(session, "goal", goal_id)


@router.post("/{goal_id}/items", status_code=201)
def add_item(goal_id: int, body: ItemCreate, session: Session = Depends(get_session)) -> dict:
    goal = goals.get(session, goal_id)
    goals.add_item(session, goal, body.text, body.done, body.id)
    session.commit()
    return _out(session, goal)


@router.patch("/{goal_id}/items/{item_id}")
def update_item(goal_id: int, item_id: int, body: ItemUpdate, session: Session = Depends(get_session)) -> dict:
    goals.update_item(session, goal_id, item_id, **body.model_dump())
    session.commit()
    return _out(session, goals.get(session, goal_id))


@router.delete("/{goal_id}/items/{item_id}")
def delete_item(goal_id: int, item_id: int, session: Session = Depends(get_session)) -> dict:
    gone = goals.delete_item(session, goal_id, item_id)
    session.commit()
    return gone
