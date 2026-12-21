"""Planning asks the notes answer with a list, not a fragment (L-chat-340): "am I free on Wednesday" lists what is
dated on that day, its recurring habits included, after No, or says Yes, free (L-chat-483); "what should I study first" puts what is dated
soonest first, overdue before it, then the open tasks."""

from __future__ import annotations

import dataclasses
import re
from datetime import timedelta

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
_PART = lazy_compile(r"\b(morning|afternoon|evening|night|tonight)\b", re.I)
_CLOCK = lazy_compile(r"\b(\d{1,2})(?::(\d\d))?\s?(am|pm)\b", re.I)
_HOURS = {"morning": (5, 12), "afternoon": (12, 17), "evening": (17, 22), "night": (18, 29), "tonight": (18, 29)}


def _in_part(text: str, part: str) -> bool:
    """Whether a dated line falls in the asked part of the day; a line with no clock time could be any, so it counts."""
    clock = _CLOCK.search(text)
    if clock is None:
        return True
    hour = int(clock.group(1)) % 12 + (12 if clock.group(3).lower() == "pm" else 0)
    low, high = _HOURS[part]
    return low <= hour < high or low <= hour + 24 < high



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
    part = _PART.search(text)
    span = plan._range_words(start, end, said, today)  # noqa: SLF001
    if yes_no and start == end and _free_part(found, part):
        return _free_then(ctx, win, part.group(1).lower(), span)
    if found or usual:
        return _verdict(plan._due(ctx, win), yes_no, bool(found), span)  # noqa: SLF001
    return Reply(f"{'Yes, nothing' if yes_no else 'Nothing'} is dated {span}, so you look free.")


def _free_part(found: list, part) -> bool:  # noqa: ANN001
    """Dated items, none in the part of the day asked about."""
    return bool(found and part and not any(_in_part(e.text, part.group(1).lower()) for e in found))


def _verdict(reply: Reply | None, yes_no: bool, dated: bool, span: str) -> Reply | None:
    """The day's reply with its verdict: No before dated items; free before routines alone, which are only what usually happens."""
    if reply is None or dated:
        return dataclasses.replace(reply, text=f"No. {reply.text}") if reply is not None and yes_no else reply
    routines = reply.text.split("\n", 1)[-1]
    return dataclasses.replace(reply, text=f"{'Yes, nothing' if yes_no else 'Nothing'} is dated {span}, so you look free.\n{routines}")


def _free_then(ctx: Ctx, win: tuple, part: str, span: str) -> Reply:
    """"am I free on Thursday night" with only a 2pm item: the asked part of the day is free (L-chat-942)."""
    reply = plan._due(ctx, win)  # noqa: SLF001
    head = f"Yes, nothing is dated on the {part.replace('tonight', 'night')} of {span}, so you look free then."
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
