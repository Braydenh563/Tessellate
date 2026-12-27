"""What a question asks for, where a later note changed it: "when is the launch" is the new day, not the first one written,
nor the one a reminder is still set for.

The change is read by rule (`ai/moved_on.py`), so the answer is the same with a model or without: with one it is handed
over as facts. A question that names more than one changed thing, or none, is left to the readers after this one.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.core import note_marks
from tessellate.ai import cite_marks, grounding, moved_on, realise, study
from tessellate.ai.tools._common import _visible
from tessellate.api import library_offers, moved_out
from tessellate.core import config
from tessellate.core.calendar_words import MONTHS, day_said
from tessellate.core.database import Entry
from tessellate.repo import reminders as reminder_repo

_WHEN = re.compile(
    r"^(?:(?:so|and|ok|hey) )?(?:when(?:'s| is| are| does| do| will)\b|(?:what|which) (?:day|date|time)\b)(?P<about>.+)$|"
    r"^is (?P<still>.+) still (?:on|happening|going ahead)\b|"
    r"^(?:is there|do (?:i|we) have|have (?:i|we) (?:got|set)) (?:a|an|any) (?P<what>(?:[\w'-]+ ){0,3})(?:date|day|time)(?: (?:set|yet|agreed))? for (?P<whose>.+)$", re.I)
_MUCH = re.compile(r"^(?:(?:so|and|ok|hey) )?(?:how much\b(?P<about>.+)|what(?:'s| is| does| are)\b(?P<worth>.*\b(?:price|cost|costs|quote|budget|fee|rent|deposit|bill)\b.*))$", re.I)
_CHOSE = re.compile(
    r"^(?:(?:so|and|ok|hey) )?(?:what|which|who)\b(?P<about>.*\b(?:decided?|choose|chose|chosen|pick(?:ed)?|us(?:e|ed|ing)|go(?:ing)? with|went with|settled? on)\b.*)$", re.I)
#: "What's the latest on the fence?": whatever kind of change it was.
_LATEST = re.compile(
    r"^(?:(?:so|and|ok|hey) )?(?:(?:what(?:'s| is)|any) (?:the )?(?:latest|news|updates?|status|state|new)\b(?: (?:news|update|word))?(?: (?:on|with|about|for|of|from))?|"
    r"(?:what (?:happened|changed|has changed)|has anything changed) (?:to|with|about|on|for))\b(?P<about> .+)$", re.I)
#: The day out and the day back stand in one sentence; this asks for the second.
_COMING_BACK = re.compile(r"\b(?:back|return(?:ing)?|home|leave|leaving|end(?:s|ing)?|finish(?:es)?)\b", re.I)
#: "The latest on the fence price" is its amount alone, though the fence has a new supplier too.
_PRICED = re.compile(r"\b(?:price|cost|costs|quote|budget|fee|rent|deposit)\b", re.I)
_ASKS = ((_LATEST, (moved_on.DATE, moved_on.OFF, moved_on.AMOUNT, moved_on.PICK)), (_WHEN, (moved_on.DATE, moved_on.OFF)), (_MUCH, (moved_on.AMOUNT,)), (_CHOSE, (moved_on.PICK,)))
#: The newer notes read to see that a change is the latest word on its subject.
_NEWER_READ = 200
#: What a question says besides the thing it asks about.
_ASKING = frozenset(study.content_stems(
    "when what which who day date time much price cost costs quote budget fee rent decide decided choose chose chosen pick picked use used using go going with went "
    "settle settled happen happening start starts begin begins now again currently still exactly we our us have did does will charge charging pay paying need back return returning home leave leaving end finish"
))


def asked_for(question: str) -> tuple[tuple[str, ...], frozenset[str]]:
    """The kinds of fact a question asks for, and the words of what it asks about."""
    text = " ".join(question.split()).rstrip("?!. ")
    for shape, kinds in _ASKS:
        if m := shape.search(text):
            words = frozenset(study.content_stems(" ".join(v for v in m.groupdict().values() if v))) - {"new"}
            if shape is _LATEST and _PRICED.search(text):
                kinds = (moved_on.AMOUNT,)
            words = words - _ASKING or words
            #: "My dentist appointment": the notes say dentist, and need not say appointment.
            return kinds, words - moved_on.SAYS_NO_MORE or words
    return (), frozenset()


def _names(change: moved_on.Change) -> frozenset[str]:
    """Who and what the two notes name anywhere: "the Harlow launch" is the launch of the note headed Harlow."""
    found = (w for f in (change.was, change.now) for words in moved_on.capitals(f.note.content) for w in words)
    return frozenset(study.content_stems(" ".join(found)))


def _is_about(change: moved_on.Change, asked: frozenset[str]) -> bool:
    said = frozenset(study.content_stems(f"{change.was.clause} {change.was.said} {change.now.clause} {change.now.said}"))
    return bool(asked & (change.was.about | change.now.about)) and asked <= said | _names(change)


def _is_its_news(session: Session, change: moved_on.Change, asked: frozenset[str]) -> bool:
    """"What's the latest on Harlow": the launch in the note headed Harlow moved, and no note about Harlow is newer."""
    if not asked <= _names(change):
        return False
    written = session.query(Entry.created_at).filter(Entry.id == change.now.note.id).scalar_subquery()
    since = session.query(Entry.content).filter(Entry.created_at > written, *_visible()).order_by(Entry.created_at.desc()).limit(_NEWER_READ)
    return not any(asked <= frozenset(study.content_stems(content or "")) for (content,) in since)


def _held(fact: moved_on.Fact) -> dict:
    return {"id": fact.note.id, "content": fact.note.content}


def _from(fact: moved_on.Fact, today: date) -> str:
    """The words and the note they are in: "“moved to 26 January”, from your [Harlow](#/notes/3) note of 11 December"."""
    note = _held(fact)
    if cite_marks.is_its_name(note, fact.quoted):
        return cite_marks.quoted(note, fact.quoted, fact.at.date(), today)
    return f"“{fact.quoted}”, from {cite_marks.named(note, fact.at.date(), today)}"


_MIND = re.compile(r"(?:i(?:'ve| have)? )?changed my mind\b", re.I)


def _lead(change: moved_on.Change, today: date) -> str:
    now = change.now
    if now.kind == moved_on.OFF:
        return f"It is off: {_from(now, today)}"
    if now.kind == moved_on.PICK and (mind := _MIND.match(now.quoted)):
        #: Told, not pasted: "You changed your mind: you use Postgres, not MongoDB, for the reporting service."
        note, day = _held(now), day_said(now.at.date(), today)
        where = f"[That is what you wrote]({note_marks.address(note)}) on {day}" if cite_marks.is_its_name(note, now.quoted) else f"That is in {cite_marks.named(note, now.at.date(), today)}"
        said = realise.mend_splice(realise.shift_person(f"I changed my mind{now.quoted[mind.end():]}")).rstrip(". ")
        return f"{said[:1].upper()}{said[1:]}. {where}"
    value = f"{now.value:%A} {day_said(now.value.date(), today)}" if now.kind == moved_on.DATE else now.phrase
    return f"**{value}**: {_from(now, today)}"


def _left_behind(session: Session, change: moved_on.Change, today: date) -> str:
    """The reminder still set for the old day, which would ring on it."""
    waiting = reminder_repo.open_on_notes(session, [change.was.note.id])
    said = moved_out.for_reminders(session, waiting)
    late = next((r for r in waiting if said.get(r.id, {}).get("key") == change.key), None)
    if late is None:
        return ""
    return f"\n\nYour reminder [{late.text}](#/reminders/{late.id}) is still set for {day_said(config.loaded_users_clock(late.due_at).date(), today)}."


def _the_one(held: list[moved_on.Change], question: str) -> moved_on.Change | None:
    """The one change asked about; None when they are of different things. A trip's two days are one thing said once."""
    if len({(c.now.note.id, c.now.place, c.now.clause) for c in held}) != 1:
        return None
    turn = (max if _COMING_BACK.search(question) else min)(c.now.turn for c in held)
    held = [c for c in held if c.now.turn == turn]
    return max(held, key=lambda c: c.was.at) if len({c.now.value for c in held}) == 1 else None


def _newest(held: list[moved_on.Change]) -> list[moved_on.Change]:
    last = {(c.now.note.id, c.now.place, c.now.clause): c for c in sorted(held, key=lambda c: c.was.at)}
    return sorted(last.values(), key=lambda c: c.now.at, reverse=True)


def _each(held: list[moved_on.Change], today: date) -> str:
    """Several things changed about what is asked: each as it stands, the newest first."""
    return "\n".join(f"- {_lead(c, today)}; before that “{c.was.quoted}”" for c in _newest(held))


#: Words that ask about the figure to come, not the one that holds today.
_AHEAD = re.compile(r"\b(?:new|will|next|going (?:to|up|down))\b", re.I)


#: The words that put a figure ahead of the line that says it, and those that say it has happened.
_COMING = re.compile(r"\b(?:will|going to|(?:is|are) (?:to|due|set|about)|goes|going (?:up|down)|ris(?:es|ing)|increas(?:es|ing)|drops|dropping|"
                     r"becom(?:es|ing)|chang(?:es|ing))\b|['\u2019]ll\b", re.I)
_HAPPENED = re.compile(r"\b(?:went|gone|rose|risen|increased|raised|dropped|fell|became|changed|moved|was|has|have|had|now|charged)\b", re.I)
_PARTS = re.compile(r"[;.!?]\s+|,\s+|\s+[-\u2013\u2014]\s+|[()]|\s+(?:and|but|because|so)\s+", re.I)
#: A part that says only when: "From January", "starting on 1st March".
_ONLY_WHEN = re.compile(r"(?:(?:starting|from|on|and|next|the|\d{1,2}(?:st|nd|rd|th)?)\s*)*", re.I)


def _own_words(fact: moved_on.Fact) -> str:
    """The part of the sentence the figure is in, with any part beside it that says only when it starts."""
    parts = [p.strip(" .!?") for p in _PARTS.split(fact.said) if p and p.strip(" .!?")]
    at = next((i for i, p in enumerate(parts) if fact.phrase in p), None)
    if at is None:
        return ""
    beside = [p for i, p in enumerate(parts) if abs(i - at) == 1 and moved_on.STARTS.search(p) and _ONLY_WHEN.fullmatch(moved_on.STARTS.sub("", p).strip())]
    return ", ".join([parts[at], *beside])


def _starts(change: moved_on.Change, question: str, today: date) -> date | None:
    """The month a new figure starts, when its own words say it is still to come and the question is not about then
    ("goes up in January", asked in December): until it does, the old figure is the answer. Told as past, it holds."""
    now = change.now
    if change.kind != moved_on.AMOUNT:
        return None
    words = _own_words(now)
    if not (said := moved_on.STARTS.search(words)) or not (_COMING.search(words) or (said["onward"] and not _HAPPENED.search(words))):
        return None
    month = [m.lower() for m in MONTHS].index(said["month"].lower()) + 1
    #: The next such month after the line was written ("in January", written in December, is the year after).
    start = date(now.at.year + (month < now.at.month), month, 1)
    named = re.search(rf"\b{said['month']}\b", question, re.I)
    return None if start <= today or named or _AHEAD.search(question) else start


def told(session: Session, question: str, now: datetime) -> tuple[str, list[moved_on.Fact]]:
    """The value as it stands, what it was, and any reminder left on the old day, with the lines it is read off; "" when no
    later note changed what is asked."""
    kinds, asked = asked_for(question)
    if not asked:
        return "", []
    today, news = now.date(), bool(_LATEST.search(" ".join(question.split())))
    held = _held_of(session, kinds, asked, news)
    change = _the_one(held, question)
    if change is None:
        return (_each(held, today), [f for c in _newest(held) for f in (c.now, c.was)]) if news else ("", [])
    return ("", []) if change.kind == moved_on.DATE and change.now.value.date() < today else _one(session, change, question, today)


def _held_of(session: Session, kinds: tuple[str, ...], asked: frozenset[str], news: bool) -> list[moved_on.Change]:
    """The changes that are about what is asked, less those the person said no to."""
    no = set(library_offers.kept_back())
    changes = [c for c in moved_on.ledger(session).changes if c.kind in kinds and c.key not in no]
    return [c for c in changes if _is_about(c, asked)] or [c for c in changes if news and _is_its_news(session, c, asked)]


def _one(session: Session, change: moved_on.Change, question: str, today: date) -> tuple[str, list[moved_on.Fact]]:
    was = change.was
    if change.kind == moved_on.DATE and change.now.value.date() < today:
        return "", []
    if starts := _starts(change, question, today):
        said = (f"**{was.phrase}**: {_from(was, today)}. From {starts:%B} it is **{change.now.phrase}**: {_from(change.now, today)}.")
        return said, [was, change.now]
    before = f"One line up it said “{was.quoted}”." if was.note.id == change.now.note.id else f"Before that, {cite_marks.says(_held(was), f'“{was.quoted}”', was.at.date(), today, verb='said')}."
    return f"{_lead(change, today)}. {before}{_left_behind(session, change, today)}", [change.now, was]


def answer(session: Session, question: str, now: datetime) -> str:
    return told(session, question, now)[0]


def as_events(said: str, facts: list[moved_on.Fact]) -> list[dict] | None:
    """The answer and the notes it is read off: with no grounding its foot named no source."""
    rows = list({(f.note.id, f.quoted): {"note_id": f.note.id, "sentence": f.quoted} for f in facts}.values())
    return [{"type": "answer", "delta": said}, grounding.listed_event(rows)] if said else None


def events(session: Session, question: str, now: datetime) -> list[dict] | None:
    return as_events(*told(session, question, now))
