"""One door for what the app answers with no model and no search (INBOX 1351):
study help (`composer_study`), deadlines and plans (`composer_plan`), the next
rung of arithmetic, dates and counts (`composer_calc`), and "open it" on the
note the last answer named.

`answer(ctx)` returns a `Reply` or None; None leaves the question to the
older readers. The route builds the `Ctx` (`routes_chat._extra_events`).
"""

from __future__ import annotations

import re

from tessellate.ai import composer_ages, composer_amounts, composer_feeling, composer_limits, composer_measures, composer_calc, composer_diagrams, composer_query, composer_records, composer_sources, composer_follow, composer_free, composer_goals, composer_money_rows, composer_notes, composer_plan, composer_read_next, composer_reminders, composer_quick, composer_study, composer_switch, composer_walk, composer_web, composer_happened, composer_realise_check, composer_records_floor, composer_topics, composer_follow_rank, composer_aliases  # noqa: F401  # re-exported (tests/test_composer_boundary.py)
from tessellate.ai import composer_forms, composer_which_day
from tessellate.ai.composer_study import Ctx, Reply

# Read through this front door (the one the boundary test counts): `composer_walk` by the walk route,
# `composer_happened` by the period recaps, `composer_realise_check` by the chat route's last mend, the records readers by their routes and tests.
__all__ = ["composer_aliases", "composer_records_floor", "composer_follow_rank", "composer_walk", "composer_happened", "composer_realise_check", "composer_query", "composer_records", "composer_sources", "composer_money_rows", "composer_topics"]

_OPEN_IT = re.compile(
    r"^(?:ok(?:ay)?[, ]+|please[, ]+|can you |could you )*(?:open|show|go to|take me to|pull up|bring up|jump to|let me see)\s+"
    r"(?:(?:it|that|this|that one|this one|that note|the note|the same one)|the (first|second|third|fourth|last|1st|2nd|3rd|top|latest|newest) (?:one|note|result|match))"
    r"\s*(?:please|for me|now)?\W*$", re.I)
_ORDINAL = {"first": 0, "1st": 0, "top": 0, "latest": 0, "newest": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "last": -1}
_LINKED = re.compile(r"\[\*{0,2}([^\]\n]{1,300}?)\*{0,2}\]\(#/notes/(\d+)\)")


def open_it(ctx: Ctx) -> Reply | None:
    """"Open it" after an answer that named notes: a link to the note, the
    first it named or the one the ordinal picks."""
    found = _OPEN_IT.match(" ".join((ctx.asked or ctx.question or "").split()))
    if not found or not ctx.history:
        return None
    named: list[tuple[str, str]] = []
    for title, ident in _LINKED.findall(ctx.last_answer):
        if ident not in [i for _t, i in named]:
            named.append((title, ident))
    if not named:
        return None
    index = _ORDINAL.get((found.group(1) or "first").lower(), 0)
    if index >= len(named) and index != -1:
        return Reply(f"My last answer named only {len(named)} note{'s' if len(named) != 1 else ''}.")
    title, ident = named[index]
    lead = composer_study.pick(ctx.seed, "openit", ("Here it is:", "Opening it:", "Right here:"))
    return Reply(f"{lead} [**{title}**](#/notes/{ident})")


_START_IT = re.compile(
    r"^(?:ok(?:ay)?[, ]+|please[, ]+|can you |could you |how do i |how can i |how to )*"
    r"(?:(?:start|turn on|switch on|enable|run|launch|set up|fix)\s+(?:it|that|this|the search(?: service)?|searxng|web search)(?:\s+(?:up|on))?|(?:turn|switch) (?:it|that|this) on)\s*(?:please|for me|now)?\W*$", re.I)
_SEARCH_DOWN = re.compile(r"searxng|web search|search service", re.I)


def start_it(ctx: Ctx) -> Reply | None:
    """"Start it" after a reply that said the search service is off: the same
    buttons a failed search shows (Start SearXNG when the app can launch it,
    Set it up in Settings, Open the web panel, another search service), not a
    command to paste. Never runs anything itself; the button does."""
    if not _START_IT.match(" ".join((ctx.asked or ctx.question or "").split())):
        return None
    if not _SEARCH_DOWN.search(ctx.last_answer or "") and not re.search(r"searxng|web search", ctx.question, re.I):
        return None
    said = composer_web.start_reply(can_start=composer_web.can_start_here())
    return Reply(said["text"], offer=said["offer"])


def _form(ctx: Ctx) -> Reply | None:
    """The card a form, table or board named in words is filled in on."""
    spec = composer_forms.asked(ctx.question)
    return Reply(f"Fill this in, then press {spec['submit']}.", form=("custom", spec)) if spec else None


def answer(ctx: Ctx) -> Reply | None:
    if drawn := _form(ctx):
        return drawn
    for first in (open_it, start_it, composer_study.deck_saved, composer_switch.answer, composer_study.open_named, composer_diagrams.answer, composer_goals.answer, composer_free.answer, composer_read_next.answer):
        if opened := first(ctx):
            return opened
    if composer_study.match(_plain(ctx)) is not None and not composer_plan.asks_schedule(_plain(ctx)):
        return composer_study.answer(ctx)
    readers = (composer_ages, composer_feeling, composer_limits, composer_amounts, composer_measures, composer_follow, composer_notes, composer_reminders, composer_plan, composer_quick, composer_calc, composer_study)
    return next((said for reader in readers if (said := reader.answer(ctx))), None)


def asks_worked(question: str) -> bool:
    """Whether `worked` could answer: read before the whole pool is loaded."""
    return composer_limits.asks(question) or composer_which_day.read(question) is not None or composer_forms.asked(question) is not None


def _which_day(ctx: Ctx) -> Reply | None:
    from tessellate.ai import composer_lists, composer_small  # at the call: both read this door

    return composer_which_day.answer(ctx, composer_small._views, composer_lists._find_only, composer_lists._day)  # noqa: SLF001


def worked(ctx: Ctx) -> Reply | None:
    """A price against the notes' stated limit, the app's sum, for the turn a model answers too (L-chat-953): a
    1.5B model handed both figures said "you can afford it" of a car $200 over budget. So are two of the notes' days set against each other. A form asked for as well:
    Ask gives a model no tool to draw one with, so it described the form in words."""
    return _form(ctx) or composer_limits.answer(ctx) or _which_day(ctx)


def when(ctx: Ctx, text: str) -> Reply | None:
    """The reminders' answer or the plan's "when", for the turn a model answers too (`api/chat_extra`, audit 2 G3
    parity): through this door, not the two modules."""
    return composer_reminders.answer(ctx) or composer_plan._when_reply(ctx, text)  # noqa: SLF001


def _plain(ctx: Ctx) -> str:
    text = ctx.question
    if ctx.follow_kind == "length" and text.lower().startswith("briefly,"):
        text = text[8:].strip()
    return re.sub(r"\s+in detail\W*$", "", text, flags=re.I) if ctx.follow_kind == "length" else text


def drawn_asks(question: str) -> bool:
    """A diagram or a form card asked for, so not rows to list."""
    return bool(more_asks(question) or composer_forms.asked(question))


def more_asks(question: str) -> str | None:
    """The kanban, XY chart, quadrant or sequence a question asks for, or None
    (`composer_mermaid_more`, L-chat-414). The chat and the writing room reach
    it through here, the composer's door (tests/test_composer_boundary.py)."""
    from tessellate.ai import composer_mermaid_more

    return composer_mermaid_more.asks(question)


def more_answer(question: str, notes: list[dict], *, open_id: int | None = None) -> dict | None:
    """That diagram drawn from the notes, or a line that says why not."""
    from tessellate.ai import composer_mermaid_more

    return composer_mermaid_more.answer(question, notes, open_id=open_id)


def more_drafted(instruction: str, sources: list[dict] | None) -> tuple[str, str] | None:
    """The writing room's draft of one of those kinds, or None."""
    from tessellate.ai import composer_mermaid_more

    return composer_mermaid_more.drafted(instruction, sources)
