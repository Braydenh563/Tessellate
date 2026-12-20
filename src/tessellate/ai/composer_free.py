"""Planning asks the notes answer with a list, not a fragment (L-chat-340): "am I free on Wednesday" lists what is
dated on that day, its recurring habits included, after No, or says Yes, free (L-chat-483); "what should I study first" puts what is dated
soonest first, overdue before it, then the open tasks."""

from __future__ import annotations

import dataclasses
import re
from datetime import timedelta

from tessellate.ai import composer_habits as habits
from tessellate.ai import composer_plan as plan
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core.lazyre import lazy_compile

_LEAD = r"(?:(?:please|pls|can you|could you|hey|ok|okay|so|and|right)[, ]+)*"
_FREE = lazy_compile(
    rf"^{_LEAD}(?:(?:am i|are we) (?:free|available|around)|do (?:i|we) have (?:any |enough )?(?:time|room|space|a gap|a slot|a window)|"
    rf"(?:have|got) (?:i|we) (?:got )?(?:any )?(?:time|room))\b", re.I)
_FIRST = lazy_compile(
    rf"^{_LEAD}(?:(?:what|which)(?:'s|’s| is)? (?:(?:should|do|shall|must) (?:i|we) )?"
    r"(?:(?:do|tackle|start|work on|finish|study|revise|deal with|handle|begin)(?: \w+){0,2} )?first|what (?:comes|is due) first)\W*$", re.I)
_AM_I_FREE = lazy_compile(rf"^{_LEAD}(?:am i|are we) (?:free|available|around)\b", re.I)
HORIZON = 366


def _free(ctx: Ctx, text: str) -> Reply | None:
    today = ctx.now.date()
    win = plan.window(text, today)
    if win is None or win[1] < today:
        return None
    start, end, said = win
    found, overdue = plan.events(ctx, start, end)
    found = habits.add(ctx, found, start, end)
    #: "am I free on 18 December" is a yes or no question: it opens on No before the day's items, Yes before an empty day
    #: (L-chat-483); "do I have time" is not, a dated item can leave time. A habit is no clash, and "thursday night" is not
    #: clashed with by a 2pm item (L-chat-942).
    yes_no = bool(_AM_I_FREE.match(text))
    dated, usual, clash = habits.clashing(found, text, yes_no)
    if clash:
        reply = plan._due(ctx, win)  # noqa: SLF001
        return dataclasses.replace(reply, text=f"No. {reply.text}") if reply is not None and yes_no else reply
    span = plan._range_words(start, end, said, today)  # noqa: SLF001
    free = f"{'Yes, nothing' if yes_no else 'Nothing'} is dated {span}, so you look free."
    if dated:  #: items that day, none in the part asked
        free = "Yes, nothing is timed then, so you look free."
    return Reply("\n".join([free, *habits.usual_lines(usual)]))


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
