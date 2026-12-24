"""Planning asks the notes answer with a list, not a fragment (L-chat-340): "am I free on Wednesday" lists what is
dated on that day, its recurring habits included, after No, or says Yes, free (L-chat-483); "what should I study first" puts what is dated
soonest first, overdue before it, then the open tasks."""

from __future__ import annotations

import dataclasses
import re
from datetime import timedelta

from tessellate.ai import composer_day_part, realise
from tessellate.ai import composer_plan as plan
from tessellate.ai.recognise_questions import day_part
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core import request_words
from tessellate.core.lazyre import lazy_compile

_FREE = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:(?:am i|are we) (?:free|available|around)|do (?:i|we) have (?:any |enough )?(?:time|room|space|a gap|a slot|a window)|"
    rf"(?:have|got) (?:i|we) (?:got )?(?:any )?(?:time|room))\b", re.I)
_FIRST = lazy_compile(
    rf"^{request_words.PLAN_LEAD}(?:(?:what|which)(?:'s|’s| is)? (?:(?:should|do|shall|must) (?:i|we) )?"
    r"(?:(?:do|tackle|start|work on|finish|study|revise|deal with|handle|begin)(?: \w+){0,2} )?first|what (?:comes|is due) first)\W*$", re.I)
_AM_I_FREE = lazy_compile(rf"^{request_words.PLAN_LEAD}(?:am i|are we) (?:free|available|around)\b", re.I)
HORIZON = 366



def _free(ctx: Ctx, text: str) -> Reply | None:
    today = ctx.now.date()
    win = plan.window(text, today)
    if win is None or win[1] < today:
        return None
    start, end, said = win
    found, overdue = plan.events(ctx, start, end)
    usual = plan._habit_events(ctx, start, end, found)  # noqa: SLF001
    #: "am I free on 18 December" is a yes or no question: it opens on No before the day's items, Yes before an empty day
    #: (L-chat-483); "do I have time" is not, a dated item can leave time.
    yes_no = bool(_AM_I_FREE.match(text))
    part = day_part(text)
    span = plan._range_words(start, end, said, today)  # noqa: SLF001
    if yes_no and start == end and part and found:
        held = _in_part(ctx, found, part)
        if not held:
            return _free_then(ctx, win, _part_said(ctx, start, part))
        if len(held) < len(found):
            return Reply("\n".join([f"No. {realise.counted(len(held), 'dated item').capitalize()} for {_part_said(ctx, start, part)}:", "", *(e.line() for e in held)]))
    if found or usual:
        return _verdict(plan._due(ctx, win), yes_no, bool(found), span)  # noqa: SLF001
    return Reply(f"{'Yes, nothing' if yes_no else 'Nothing'} is dated {span}, so you look free.")


def _in_part(ctx: Ctx, found: list, part: str) -> list:
    """The dated items in the part of the day asked about: by a reminder's own time, which its words do not
    hold (audit 1222 b1: a 6pm "Gym" made tomorrow morning busy), and an item with no time could be any."""
    inside, untimed, _rest = composer_day_part.split(found, part.replace("tonight", "night"), ctx.now)
    return [*inside, *untimed]


def _part_said(ctx: Ctx, day, part: str) -> str:  # noqa: ANN001
    """"tomorrow morning", "tonight", "the night of Thursday 24 December"."""
    near = {0: "today", 1: "tomorrow"}.get((day - ctx.now.date()).days)
    return composer_day_part.said(near or plan._long(day), part.replace("tonight", "night"))  # noqa: SLF001


def _verdict(reply: Reply | None, yes_no: bool, dated: bool, span: str) -> Reply | None:
    """The day's reply with its verdict: No before dated items; free before routines alone, which are only what usually happens."""
    if reply is None or dated:
        return dataclasses.replace(reply, text=f"No. {reply.text}") if reply is not None and yes_no else reply
    routines = reply.text.split("\n", 1)[-1]
    return dataclasses.replace(reply, text=f"{'Yes, nothing' if yes_no else 'Nothing'} is dated {span}, so you look free.\n{routines}")


def _free_then(ctx: Ctx, win: tuple, said: str) -> Reply:
    """"am I free on Thursday night" with only a 2pm item: the asked part of the day is free (L-chat-942)."""
    reply = plan._due(ctx, win)  # noqa: SLF001
    head = f"Yes, nothing is dated {'on ' if said.startswith('the ') else ''}{said}, so you look free then."
    return Reply(f"{head} The day has other items:\n" + reply.text.split("\n", 1)[-1].lstrip("\n"), asks=reply.asks) if reply is not None else Reply(head)


def _first(ctx: Ctx) -> Reply | None:
    today = ctx.now.date()
    found, overdue = plan.events(ctx, today, today + timedelta(days=HORIZON))
    items = sorted([*overdue, *found], key=lambda e: e.day)
    if items:
        lines = ["Start with what is due soonest."]
        lines += plan._grouped(items[:4], today, limit=4)  # noqa: SLF001
        return Reply("\n".join(lines))
    tasks = plan._tasks(ctx, today, today + timedelta(days=HORIZON))  # noqa: SLF001
    if not tasks:
        return None
    lines = ["Nothing is dated, so the order is yours. The open tasks, as written:"]
    lines += [f"- {task} ([{note.get('title') or 'note'}](#/notes/{note['id']}))" for task, note, _d in tasks[:4]]
    return Reply("\n".join(lines))


def answer(ctx: Ctx) -> Reply | None:
    text = " ".join((ctx.question or "").split())
    if not text or len(text) > 200:
        return None
    if _FREE.match(text):
        return _free(ctx, text)
    if _FIRST.match(text):
        return _first(ctx)
    return None
