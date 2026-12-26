"""The Statistics page's ask box (INBOX 1319; owner, 2026-12-22): a question about the notebook answered from the counts,
in plain sentences, with no model.

`stats_read.py` reads the question, `stats_say.py` counts and says it; Chat calls the same two (`stats_say.reply`), so
the two boxes give one number. What is here is what only this box is asked: which features are used, from the usage
ledger. A question about one note by its place ("my third note") is `note_order`'s, one about what was done is
`activity_ask`'s, and one that nothing here counts is told what can be.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import activity_ask, composer_smalltalk, note_order, question_noise, stats_say
from tessellate.ai.stats_read import Ask, Miss
from tessellate.ai.stats_say import Counted

#: Two examples, not the capability paragraph: "hello" and every unknown got the whole list (second audit, composed list).
HELP_LINE = 'That was not understood. Statistics counts notes by day or week, streaks, tags, links and use of the app. Try "summarise my month".'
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


def ask(question: str, session: Session, now: datetime, usage_summary: dict, first_day: int = 0, before: str = "") -> Counted:
    """The answer to one question about the page's figures, going on from the question `before` it where it does. Never
    raises for a question it cannot count: it says what it can."""
    asked = (question or "").strip()
    read, said = stats_say.reply(asked, session, now, first_day, before)
    if isinstance(read, Ask):
        return said or (_usage(usage_summary) if read.op == "usage" else _unused(usage_summary))
    placed = _placed(asked, session, now)
    if placed or isinstance(read, Miss):
        return placed or said
    done = activity_ask.answer(asked, session, now) if asked else None
    if done:
        return Counted(done.kind, done.text, done.facts, done.offer)
    return Counted("social", _spoken(asked, now)) if question_noise.social_kind(asked) else Counted("none", HELP_LINE)


def _spoken(message: str, now: datetime) -> str:
    """A hello, a thank you or an "ok" is answered as Chat answers it, never "that was not understood"."""
    line = composer_smalltalk.social(message, first_turn=True, hour=now.hour)
    return line if line.endswith("?") else f"{line} {INVITE}"
