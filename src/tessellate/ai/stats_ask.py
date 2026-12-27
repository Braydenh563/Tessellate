"""The Statistics page's ask box (INBOX 1319; owner, 2026-12-22): a question about the notebook answered from the counts,
in plain sentences, with no model.

`stats_read.py` reads the question, `stats_say.py` counts and says it; Chat calls the same two (`stats_say.reply`), so
the two boxes give one number. What is here is what only this box is asked: which features are used, from the usage
ledger. A question about one note by its place ("my third note") is `note_order`'s, one about what was done is
`activity_ask`'s, and one that nothing here counts is told what can be.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import activity_ask, aged_tasks, composer_smalltalk, meetings_when, note_order, query_answer, query_read, query_say, question_noise, set_summary, stats_group, stats_say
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


def _top_tag(said: query_say.Said) -> dict | None:
    """ "Which tag has the most notes": the tag and how many, which opens those notes."""
    rows = said.found.rows if said.found else []
    if said.plan.kind != "tag" or said.plan.sort != "notes" or len(rows) != 1:
        return None
    return {"label": rows[0]["_title"], "count": len(rows[0]["notes"]), "opens": opens("notes", None, Narrow(tag=rows[0]["_title"]))}


def _the_one(said: query_say.Said) -> dict | None:
    """The one thing an answer is of, which it opens."""
    rows = said.found.rows if said.found and not said.plan.agg else []
    return {"kind": said.plan.kind, "id": rows[0]["id"]} if len(rows) == 1 and "id" in rows[0] else None


def _tabled(asked: str, session: Session, now: datetime, before: str, by_day: bool) -> tuple[Counted | None, Counted | None]:
    """(the answer from the notebook's own tables, what stopped it): the reader Chat asks too (`query_answer`)."""
    said, book = query_answer.answer(set_summary.listing(asked, session, now), session, now, [before] if before else ()), query_answer.query_kinds.book(session, now)
    #: "When did I write the compost ratio note" names one note: no share of anything, whatever its title says.
    if by_day and not (isinstance(said, query_say.Said) and said.plan.agg == "tell"):
        return None, None
    if isinstance(said, query_answer.Unread):
        return None, Counted("none", query_say.miss(said, book), next=[f"List my {query_answer.query_kinds.KINDS[said.plan.kind if said.plan else 'note'].many}"])
    if said is None:
        return None, None
    things = [{**thing, "opens": opens("notes", None, Narrow(tag=thing["title"]))} if thing["kind"] == "tag" else thing for thing in query_say.things(said, book)]
    one, facts = _the_one(said), said.facts
    if top := _top_tag(said):
        one, facts = top["opens"], [top]
    return Counted("table", said.plain, facts, value=int(said.value) if said.value is not None else None, opens=one, chart=_drawn(said), next=said.next, asked=query_say.question(said.plan, book), things=things), None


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


def _opened(tabled: Counted, said: Counted | None) -> Counted:
    """The table's answer with the counts' own lists behind its numbers, where the two count the same things."""
    if said is None:
        return tabled
    lists = {(str(f["label"]).casefold(), f["count"]): f["opens"] for f in said.facts if f.get("opens")}

    def behind(rows: list[dict], n: str) -> list[dict]:
        return [{**row, "opens": row["opens"] or lists.get((str(row["label"]).casefold(), row[n]))} for row in rows]

    tabled = replace(tabled, facts=behind(tabled.facts, "count"), chart=tabled.chart and {**tabled.chart, "rows": behind(tabled.chart["rows"], "value")})
    if tabled.value is None or tabled.value != said.value:
        return tabled
    return replace(tabled, facts=tabled.facts or said.facts, opens=tabled.opens or said.opens)


def _early(asked: str, session: Session, now: datetime, before: str) -> Counted | None:
    """What no count of the page's answers: the oldest or newest still to do, one note by its place, meetings by the day
    each one is (L-chat-9200, with the head of what Chat says), the days written on."""
    if want := aged_tasks.of_the_talk(asked, [before] if before else []):
        return Counted("tasks", aged_tasks.answer(want, session, now, linked=False), asked=asked)
    if query_answer.by_its_place(asked):
        return _placed(asked, session, now) or _not_a_figure(asked, session, now)
    if met := meetings_when.answer(session, asked):
        return Counted("table", met.split(":\n\n")[0].rstrip(".") + ".")
    #: The days written on, listed, missed or as a share: the counts by day give only a total (L-chat-7411).
    if re.search(r"\bhow many (?:missed|listed|whole|share) days\b", query_read.plain(asked)):
        return _tabled(asked, session, now, before, False)[0]
    return None


def ask(question: str, session: Session, now: datetime, usage_summary: dict, first_day: int = 0, before: str = "") -> Counted:
    """The answer to one question about the page's figures, going on from the question `before` it where it does. Never
    raises for a question it cannot count: it says what it can."""
    asked = (question or "").strip()
    if early := _early(asked, session, now, before):
        return early
    read, said = stats_say.reply(asked, session, now, first_day, before)
    tabled, missed = _tabled(asked, session, now, before, charted(read, asked))
    if tabled:
        #: A question that stands on its own is repeated as it was typed; one that goes on from another is said in full.
        alone = _tabled(asked, session, now, "", False)[0] if before else tabled
        return _opened(replace(tabled, asked=asked) if alone and alone.asked == tabled.asked else tabled, said)
    if isinstance(read, Ask):
        return said or (_usage(usage_summary) if read.op == "usage" else _unused(usage_summary))
    if missed:
        return missed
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
