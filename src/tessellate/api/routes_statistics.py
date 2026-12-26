"""The Statistics page (owner, 2026-12-22): `GET /statistics` for one stretch of days, `GET /statistics/widgets` for the
figures the dashboard shows, `GET /statistics/items` for the things any figure on it counts, `POST /statistics/ask` for a
question over the same counts.

All of it is counted from rows with no model (`ai/stats_page.py`, `ai/stats_ask.py`). The days are the person's own
(`user_now`), and a week starts on their day. The use of the app is a ledger with no days in it (`core/usage.py`), so it
is sent whole and says since when.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.ai import activity, open_work, stats_ask, stats_book, stats_model, stats_page, stats_period, stats_widgets, study
from tessellate.ai.stats_say import Counted
from tessellate.api import chat_loaders, paging
from tessellate.core import deps, usage
from tessellate.core.config import user_now, week_first_day
from tessellate.core.deps import get_session

router = APIRouter(tags=["statistics"])

PERIODS = f"^({'|'.join(stats_period.KEYS)})$"
#: The ledger's rows a page is sent: more features than the app has.
USAGE_ROWS = 200


def _sent(marks: list[dict]) -> list[dict]:
    """A figure without its sentence: that is for the model (`stats_model`), and the page never drew it."""
    return [{key: held for key, held in mark.items() if key != "said"} for mark in marks]


@router.get("/statistics")
def statistics(
    period: str = Query("month", pattern=PERIODS),
    first: date | None = Query(None, alias="from"),
    last: date | None = Query(None, alias="to"),
    sections: bool = Query(False),
    session: Session = Depends(get_session),
) -> dict:
    """The headline alone unless `sections`: the "This week" card asks for nothing under it, and is drawn on every visit."""
    config = deps.get_config()
    now, first_day = user_now(config), week_first_day(config)
    days = stats_period.named(period, now.date(), first_day, first, last)
    used = usage.summary(config.data_dir, [])
    features = used["features"][:USAGE_ROWS]
    page = stats_page.page(session, now, days, first_day, sections)
    return {
        "as_of": now.isoformat(),
        **page,
        "headline": _sent(page["headline"]),
        "sections": [{**part, "figures": _sent(part["figures"])} for part in page["sections"]],
        "usage": {"features": features, "uses": sum(f["count"] for f in features), "since": used["since"], "unused_days": used["unused_days"]},
    }


@router.get("/statistics/widgets")
def statistics_widgets(session: Session = Depends(get_session)) -> dict:
    """The dashboard's figures, by the page's own functions (`ai/stats_widgets.py`), in one read for all of them."""
    config = deps.get_config()
    now = user_now(config)
    found = stats_widgets.widgets(session, now, week_first_day(config))
    return {"as_of": now.isoformat(), **{span: dict(zip(marks, _sent(list(marks.values())), strict=True)) for span, marks in found.items()}}


def _numbers(said: str, below: int) -> tuple[int, ...]:
    return tuple(sorted({int(one) for one in said.split(",") if one.isdigit() and int(one) < below}))


@router.get("/statistics/items")
def statistics_items(
    response: Response,
    thing: str = Query(max_length=40),
    first: date | None = Query(None, alias="from"),
    last: date | None = Query(None, alias="to"),
    category: str = Query("", max_length=200),
    tag: str = Query("", max_length=200),
    name: str = Query("", max_length=200),
    word: str = Query("", max_length=200),
    filed: str = Query("", max_length=200),
    weekdays: str = Query("", max_length=40),
    hours: str = Query("", max_length=100),
    offset: int = Query(0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """What a figure counted: every `opens` the page or an answer sends is this route's query."""
    if thing not in stats_book.THINGS:
        return {"total": 0, "value": 0, "said": "", "more": False, "rows": []}
    config = deps.get_config()
    now, first_day = user_now(config), week_first_day(config)
    days = stats_period.opened(first, last, now.date(), first_day)
    narrow = stats_book.Narrow(category, tag, name, word, _numbers(weekdays, 7), _numbers(hours, 24), filed)
    offset = paging.start(cursor, offset)
    found = stats_page.listed(session, now, thing, days, narrow, first_day, offset)
    paging.finish(response, offset, stats_page.LISTED, found["total"])
    return found


class AskBody(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    #: The last answer's `asked`, which a follow-on ("and in June?") goes on from.
    before: str = Field("", max_length=600)
    #: Who words it: the composer (counted, no model), or the model from the page's own counts (`stats_model.py`).
    by: Literal["composer", "ai"] = "composer"
    #: The days the page is on, which the model is told the counts of.
    period: str = Field("month", pattern=PERIODS)
    first: date | None = Field(None, alias="from")
    last: date | None = Field(None, alias="to")


def _by_age(age: open_work.AgeAsk, session: Session) -> Counted:
    """Open work by when each was added (L-chat-7412), from the rows Chat reads, said without its links."""
    notes = chat_loaders._notes(session)  # noqa: SLF001
    older = chat_loaders._older_open(session, notes)  # noqa: SLF001
    tasks = [(task, note) for note in [*notes, *(older() if older else [])] for task in study.open_tasks(note["content"])]
    reminders = [r for r in chat_loaders._reminders(session) if not r["done"]]  # noqa: SLF001
    said = open_work.aged(age, reminders, tasks, lambda n: activity._title_of(n["content"]), lambda d: f"{d.day} {d:%B %Y}")
    return Counted("list" if said else "none", re.sub(r"\[([^\]]*)\]\(#[^)]*\)", r"\1", said) or "Nothing is open: no reminder waits and every box is ticked.", [])


@router.post("/statistics/ask")
def ask_statistics(body: AskBody, session: Session = Depends(get_session)) -> dict:
    """"Ask about your statistics": counted sentences with no model (ai/stats_ask.py), or the model's words on the same
    counts (ai/stats_model.py)."""
    config = deps.get_config()
    now, first_day = user_now(config), week_first_day(config)
    if age := open_work.age_ask(body.question, 8):
        done = _by_age(age, session)
    else:
        done = stats_ask.ask(body.question, session, now, usage.summary(config.data_dir, []), first_day, body.before)
    sent = {name: getattr(done, name) for name in ("kind", "text", "facts", "value", "opens", "chart", "next", "asked", "things")}
    if done.kind == "none" and not done.next:
        #: Never a dead end: the questions this notebook has an answer for.
        sent["next"] = stats_page.questions(session, now, first_day)
    if body.by == "composer":
        return {**sent, "by": "composer", "note": ""}
    days = stats_period.named(body.period, now.date(), first_day, body.first, body.last)
    page = stats_page.page(session, now, days, first_day)
    #: The counting is over: a slow model must not hold the database open.
    session.close()
    said = stats_model.say(body.question, done, page, deps.get_model_manager(), deps.get_ollama())
    return {**sent, "text": said.text, "by": said.by, "note": said.note}
