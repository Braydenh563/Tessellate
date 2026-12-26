"""The composer reads the Goals table (owner, 2026-12-05: "the agent and
composer cant interact with or see goals"). Two asks, each answered only when
the goals answer it, else None and the notes' readers go on: the list ("what
goals do I have", "how are my goals going": each open goal with X of Y done
and its target date) and one goal ("what's left on Finish Tessellate": its
open steps). With no goal in the table the ask goes on to the notes tagged
or titled goal (`composer_lists`, L254). Lists (kind "list") are not goals and are not named here. It
only reads, so there is nothing to confirm; the agent's `edit_goals` writes.
`chat_extra.goal_events` hands the same answer to a model as facts.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import realise, study
from tessellate.ai.composer_study import Ctx, Reply
from tessellate.core import request_words

_LIST = re.compile(
    rf"^{request_words.LIST_LEAD}(?:(?:what are|what're|which are|what|which|show(?: me)?|list|do i have|have i got|how are|how're|how am i doing (?:on|with)|how am i getting on (?:on|with)|tell me|give me|progress on|any progress on)\s+)?"
    r"(?:(?:any|some|my|the|all|open|current|active)\s+)*(?:(?P<term>short|medium|long|someday)(?:[- ]term)?\s+)?goals?"
    r"(?: (?:do i have|have i got|are there|going|doing|so far|set|left))?\W*$", re.I)
_ONE = re.compile(
    rf"^{request_words.LIST_LEAD}(?:what(?:['’]?s| is) left (?:on|for|in|to do (?:on|for))|what(?:['’]?s| is) next (?:on|for)|"
    r"how far (?:am i|along am i|have i got|have i gotten) (?:with|on)|what are the (?:open )?steps (?:for|on|in)|(?:any )?progress (?:on|for|with))"
    r"\s+(?:my |the )?(?P<name>.+?)(?:\s+goal)?\W*$", re.I)
_NOTES = re.compile(
    rf"^{request_words.LIST_LEAD}(?:what|which)\s+notes\s+(?:are|do i have|have i got)\s+(?:on|for|in|linked to|attached to)\s+(?:my |the )?(?P<name>.+?)(?:\s+goal)?\W*$", re.I)
#: "what are my repeating lists", "show my weekly lists" (L-chat-303).
_REPEATING = re.compile(
    rf"^{request_words.LIST_LEAD}(?:(?:what are|what're|which are|what|which|show me|show|list|do i have|have i got|tell me|give me)\s+)?"
    r"(?:(?:any|some|my|the|all|open|current)\s+)*(?:repeating|recurring|(?P<every>daily|weekly|monthly))\s+(?:to[- ]?do\s+)?lists?\W*$", re.I)
#: "show my packing list", "what's on my groceries list": a Goals row of kind list, read before any note (L-chat-339).
_SHOW_LIST = re.compile(
    rf"^{request_words.LIST_LEAD}(?:show(?: me)?|open|what(?:['’]?s| is) (?:on|in)|what(?:['’]?s| is) left on|read)\s+(?:my |the )?(?P<name>.+?)\s+list\W*$", re.I)
#: The page's name in an answer: its tab's words (notes.html), which a test holds the two to.
PAGE = "Goals and lists"
#: Steps listed for one goal; more are counted.
_STEPS = 12


def _open_goals(ctx: Ctx) -> list[dict]:
    return [g for g in ctx.goals if g.get("kind", "goal") == "goal" and not g.get("done_at")]


def _when(target: str, today: date) -> str:
    """" by 31 December", or " (was due 1 December)" once past; "" when unset or unreadable."""
    try:
        day = date.fromisoformat(target or "")
    except ValueError:
        return ""
    said = realise.say_day(day, today, weekday=False)
    return f", was due {said}" if day < today else f", by {said}"


def _progress(goal: dict) -> str:
    p = goal.get("progress") or {}
    what = "items" if goal.get("kind") == "list" else "steps"
    return f"{p.get('done', 0)} of {p['total']} {what} done" if p.get("total") else f"no {what} yet"


def _link(goal: dict) -> str:
    """The goal's name in bold, as a link to it (L-general-4691): linked here, inside no bold, so the chat's own
    name linker leaves it alone."""
    return f"[**{goal['title']}**](#/notes/goals/{goal['id']})" if goal.get("id") else f"**{goal['title']}**"


def _term_of(goal: dict) -> str:
    return f", {goal['term']} term" if goal.get("term") else ""


def _list(ctx: Ctx, term: str = "") -> Reply:
    every = _open_goals(ctx)
    goals = [g for g in every if g.get("term") == term] if term else every
    if term and not goals:
        return Reply(f"No open goal is set to {term} term. A goal's menu in {PAGE} sets its term, or say “make the Learn Spanish goal {term} term”.")
    if not goals:
        return Reply(f"Every goal is achieved. {PAGE} makes a new one, or say “make a goal to …”.")
    today = ctx.now.date()
    head = f"You have {realise.count_noun(len(goals), f'open {term} term goal' if term else 'open goal')}."
    lines = [f"- {_link(g)}: {_progress(g)}{_when(g.get('target_date', ''), today)}{'' if term else _term_of(g)}" for g in goals]
    asks = [f"What's left on {g['title']}" for g in goals if (g.get("progress") or {}).get("total", 0) > (g.get("progress") or {}).get("done", 0)][:2]
    return Reply("\n".join([head, "", *lines]), asks=asks)


def _repeating(ctx: Ctx, every: str) -> Reply:
    """The open lists that repeat, each with how far this period is and how many past ones are kept."""
    rows = [g for g in ctx.goals if g.get("kind") == "list" and g.get("repeat") and not g.get("done_at") and (not every or g["repeat"] == every.lower())]
    if not rows:
        return Reply(f"No list repeats yet. A list's menu in {PAGE} sets daily, weekly or monthly, or say “make the Chores list repeat weekly”.")
    lines = [f"- {_link(g)}: repeats {g['repeat']}, {_progress(g)} this period" + (f", {realise.count_noun(g['periods'], 'past period')} kept" if g.get("periods") else "") for g in rows]
    return Reply("\n".join([f"You have {realise.count_noun(len(rows), 'repeating list')}.", "", *lines]))


def _named(ctx: Ctx, name: str) -> dict | None:
    wanted = set(study.content_stems(name)) - {"goal"}
    if not wanted:
        return None
    return next((g for g in ctx.goals if wanted <= set(study.content_stems(str(g.get("title") or "")))), None)


def _items(goal: dict) -> Reply:
    rows = [f"- {'~~' + i['text'] + '~~' if i.get('done') else i['text']}" for i in goal.get("items", [])]
    return Reply("\n".join([f"{_link(goal)}: {len(rows)} item{'' if len(rows) == 1 else 's'}.", "", *rows]) if rows else f"{_link(goal)} has no items yet.")


def _one(goal: dict, today: date) -> Reply:
    p = goal.get("progress") or {}
    again = f", repeats {goal['repeat']}" if goal.get("repeat") else ""
    head = f"{_link(goal)}: {_progress(goal)}{_when(goal.get('target_date', ''), today)}{again}{_term_of(goal)}."
    if goal.get("done_at"):
        return Reply(f"{_link(goal)} is achieved.")
    left = [i["text"] for i in goal.get("items", []) if not i.get("done")]
    if not p.get("total"):
        return Reply(head + f" Add steps in {PAGE}, or say “add a step to {goal['title']}”.")
    if not left:
        return Reply(head + f" Every step is ticked; mark it achieved in {PAGE}.")
    more = [f"and {len(left) - _STEPS} more."] if len(left) > _STEPS else []
    return Reply("\n".join([head, "", "Left to do:", *[f"- {t}" for t in left[:_STEPS]], *more]))


def _list_ask(ctx: Ctx, text: str) -> Reply | None:
    found = _SHOW_LIST.match(text)
    named = _named(ctx, found.group("name")) if found else None
    return _items(named) if named and named.get("kind") == "list" else None


def answer(ctx: Ctx) -> Reply | None:
    text = " ".join((ctx.asked or ctx.question or "").split())
    if found := _LIST.match(text):
        #: No table goals: the notes tagged or titled goal answer (`composer_lists`, L254).
        return _list(ctx, (found.group("term") or "").lower()) if any(g.get("kind", "goal") == "goal" for g in ctx.goals) else None
    if found := _REPEATING.match(text):
        return _repeating(ctx, found.group("every") or "")
    if (listed := _list_ask(ctx, text)) is not None:
        return listed
    found = _ONE.match(text)
    if found and (goal := _named(ctx, found.group("name"))):
        return _one(goal, ctx.now.date())
    if (found := _NOTES.match(text)) and (goal := _named(ctx, found.group("name"))):
        return _notes_on(goal)
    return None


def _notes_on(goal: dict) -> Reply:
    """The notes a goal points to, each a link, with the step it hangs on when it hangs on one (L-chat-279)."""
    notes = goal.get("notes") or []
    if not notes:
        return Reply(f"{_link(goal)} has no notes linked. Say “link the <note title> note to the {goal['title']} goal”.")
    steps = {i["id"]: i["text"] for i in goal.get("items", [])}
    lines = [f"- [{n['title']}](#/notes/{n['id']})" + (f" (on {steps[n['item_id']]})" if n.get("item_id") in steps else "") for n in notes[:_STEPS]]
    return Reply("\n".join([f"{_link(goal)} has {realise.count_noun(len(notes), 'note')} linked:", "", *lines]))
