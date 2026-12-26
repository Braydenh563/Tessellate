"""The Statistics page's ask box (INBOX 1319; owner, 2026-12-22): a question about the notebook answered from the counts,
in plain sentences, with no model.

`stats_read.py` reads the question, `stats_say.py` counts and says it; Chat calls the same two (`stats_say.reply`), so
the two boxes give one number. What is here is what only this box is asked: which features are used, from the usage
ledger. A question about one note by its place ("my third note") is `note_order`'s, one about what was done is
`activity_ask`'s, and one that nothing here counts is told what can be.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import activity_ask, composer_smalltalk, note_order, query_answer, query_say, question_noise, stats_group, stats_say
from tessellate.ai.stats_book import Narrow
from tessellate.ai.stats_phrase import opens
from tessellate.ai.stats_read import Ask, Miss
from tessellate.ai.stats_say import Counted

#: Two examples, not the capability paragraph: "hello" and every unknown got the whole list (second audit, composed list).
HELP_LINE = 'That was not understood. Ask how many, which or the longest of your notes, tags, reminders and files. Try "summarise my month".'
#: What a hello or a thank you is answered with, after the reply Chat gives it.
INVITE = "Ask me anything about your numbers."


def _feature(name: str) -> str:
    kind, _, rest = name.partition(":")
    #: Home's own two keys ("home:tab:graph", "home:widget:focus-today").
    if kind == "home":
        part, _, which = rest.partition(":")
        said = which.replace("-", " ")
        return f"the {said.capitalize()} tab on Home" if part == "tab" else f"the {said} widget on Home"
    if kind == "tab":
        return f"the {rest.capitalize()} tab"
    return rest.replace("-", " ") or name


def _usage(usage_summary: dict) -> Counted:
    features = [f for f in (usage_summary.get("features") or []) if f.get("count")][:5]
    if not features:
        return Counted("usage", "Nothing is counted yet. Uses are counted on this computer as you move around the app.")
    first, *rest = features
    n = int(first["count"])
    uses = f"{n:,} use{'' if n == 1 else 's'}"
    text = f"You use {_feature(first['name'])} most, {uses}."
    if rest:
        text += " Then " + ", ".join(f"{_feature(f['name'])} ({int(f['count']):,})" for f in rest) + "."
    return Counted("usage", text + " Counted on this computer only.", [{"label": _feature(f["name"]), "count": int(f["count"])} for f in features])


def _unused(usage_summary: dict) -> Counted:
    names = [_feature(n) for n in (usage_summary.get("unused") or [])]
    days = usage_summary.get("unused_days") or 90
    if not names:
        return Counted("unused", f"You have used every feature in the last {days} days.")
    return Counted("unused", f"Not used in {days} days: {', '.join(names[:8])}.", [{"label": n, "count": 0} for n in names[:8]])


def _placed(question: str, session: Session, now: datetime) -> Counted | None:
    """One note by its place in the notebook ("my third note", "my newest note"), as plain words: this box draws no links."""
    place = note_order.read(question.strip().lower())
    if place is None:
        return None
    text, _ = note_order.say(session, place, now.tzinfo, linked=False)
    return Counted("note-order" if place.n > 1 else "latest-note" if place.newest else "first-note", text)


def _tabled(asked: str, session: Session, now: datetime, before: str, by_day: bool) -> tuple[Counted | None, Counted | None]:
    """(the answer from the notebook's own tables, what stopped it): the reader Chat asks too (`query_answer`)."""
    said, book = query_answer.answer(asked, session, now, [before] if before else ()), query_answer.query_kinds.book(session, now)
    #: "When did I write the compost ratio note" names one note: no share of anything, whatever its title says.
    if by_day and not (isinstance(said, query_say.Said) and said.plan.agg == "tell"):
        return None, None
    if isinstance(said, query_answer.Unread):
        return None, Counted("none", query_say.miss(said, book), next=[f"List my {query_answer.query_kinds.KINDS[said.plan.kind if said.plan else 'note'].many}"])
    if said is None:
        return None, None
    found = said.found
    things = [{**thing, "opens": opens("notes", None, Narrow(tag=thing["title"]))} if thing["kind"] == "tag" else thing for thing in query_say.things(said, book)]
    one = {"kind": said.plan.kind, "id": found.rows[0]["id"]} if found and len(found.rows) == 1 and "id" in found.rows[0] and not said.plan.agg else None
    return Counted("table", said.plain, said.facts, value=int(said.value) if said.value is not None else None, opens=one, chart=_drawn(said), next=said.next, asked=query_say.question(said.plan, book), things=things), None


_OF_TIME = re.compile(r"\b(?:today|yesterday|before|earlier|usual|last|20\d\d|jan\w*|feb\w*|mar(?:ch)?|apr\w*|may|june?|july?|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*|days?|weeks?|months?|years?|hours?|weekdays?|when|time|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|mornings?|evenings?|nights?)\b", re.I)


def charted(read: Ask | Miss | None, asked: str) -> bool:
    """What the counts by day answer better than a table can: a run of days, the use of the app, one stretch against the
    last, a chart by date."""
    if not isinstance(read, Ask):
        return False
    if read.op in ("group", "end"):
        return (read.per or read.by) in (*stats_group.TIMES, *stats_group.CLOCKS) and bool(_OF_TIME.search(asked))
    return read.op in ("streak", "why", "share") or read.op == "compare" and len(read.periods) > 1 and bool(_OF_TIME.search(asked))


def _drawn(said: query_say.Said) -> dict | None:
    """The bars under a grouped answer, each opening the notes it counts where the page has a list of them."""
    plan, groups = said.plan, said.found.groups if said.found else []
    if not 2 <= len(groups) <= query_say.LISTED or not plan.group or ":" in plan.group:
        return None
    opened = plan.kind == "note" and plan.group in ("category", "tags") and not plan.conds
    at = "tag" if plan.group == "tags" else plan.group
    kind = query_answer.query_kinds.KINDS[plan.kind]
    return {"kind": "bars", "by": plan.group, "title": said.plain.partition(":")[0], "unit": [kind.one, kind.many],
            "rows": [{"label": name or "None", "value": round(n, 1), "opens": opens("notes", None, Narrow(**{at: name})) if opened and name else None} for name, n, _ in groups]}


def ask(question: str, session: Session, now: datetime, usage_summary: dict, first_day: int = 0, before: str = "") -> Counted:
    """The answer to one question about the page's figures, going on from the question `before` it where it does. Never
    raises for a question it cannot count: it says what it can."""
    asked = (question or "").strip()
    read, said = stats_say.reply(asked, session, now, first_day, before)
    tabled, missed = _tabled(asked, session, now, before, charted(read, asked))
    if tabled:
        return tabled
    if isinstance(read, Ask):
        return said or (_usage(usage_summary) if read.op == "usage" else _unused(usage_summary))
    if placed := _placed(asked, session, now) or missed:
        return placed
    if isinstance(read, Miss):
        return read.why == "words" and _nearest(asked, session, now) or said
    return _not_a_figure(asked, session, now)


def _not_a_figure(asked: str, session: Session, now: datetime) -> Counted:
    """What was done, a word said in passing, or the nearest figure to what was asked."""
    done = activity_ask.answer(asked, session, now) if asked else None
    if done:
        return Counted(done.kind, done.text, done.facts, done.offer)
    if question_noise.social_kind(asked):
        return Counted("social", _spoken(asked, now))
    return _nearest(asked, session, now) or Counted("none", HELP_LINE)


def _nearest(asked: str, session: Session, now: datetime) -> Counted | None:
    """A question no figure answers, about something the notebook holds: its figure, and where the rest is answered."""
    book = query_answer.query_kinds.book(session, now)
    said = query_answer.nearest(asked, book)
    if said is None:
        return None
    return Counted("none", f"{said.plain} That is what I can count of it here; Chat reads what the notes say.", said.facts, next=[query_say.question(said.plan, book), *said.next][:2])


def _spoken(message: str, now: datetime) -> str:
    """A hello, a thank you or an "ok" is answered as Chat answers it, never "that was not understood"."""
    line = composer_smalltalk.social(message, first_turn=True, hour=now.hour)
    return line if line.endswith("?") else f"{line} {INVITE}"
