"""A follow-on that leans on the last act (L-chat-1907): "and the wifi one too" after "pin the
groceries note", "move the rent note there" after "create a category Bills", "add a node Exams to
it" after a mind map was made, "delete it" after a card was turned down, "what's on it now" after a
line was added, "remind me the day before" after a note of a coming day.

Each is said again in full before a model or the composer is chosen, so both read the same act, and
whatever it does still waits on its own Confirm card. The act leaned on is read from the person's own
earlier message, never from the answer. None when the last thing said was no act.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from tessellate.ai import commands, consent, follow_dates, frame_refs, recognise, study

_LEAD = r"^(?:please )?(?:(?:can|could) you )?"
#: "and the wifi one too", "same for the wifi note": another note for the same act.
_ALSO = re.compile(
    r"^(?:(?:and|also|plus|then|now|ok|okay) )*(?:(?:do )?(?:the )?same (?:for|with|to) )?(?P<x>(?:the |my )?\w[\w' -]{0,40}? (?:one|note))(?P<too> too| as well| also)?[.!]*$", re.I)
_ALSO_CUE = re.compile(r"^(?:and|also|plus)\b|\bsame (?:for|with|to)\b", re.I)
_THERE = re.compile(rf"{_LEAD}(?P<act>(?:move|file|put) .+?) (?:in |into |to )?(?:there|that category|that one)[.!]*$", re.I)
_NODE_TO_IT = re.compile(rf"{_LEAD}add (?:a |an |the |another )?(?:node|topic|branch) (?:called |named )?(?P<t>.+?) (?:to|on|in) (?:it|that|the map|that map)[.!]*$", re.I)
_ON_IT = re.compile(r"^(?:so )?what(?:['’]s| is| does) (?:on it|in it|it say|it look like)(?: now)?[?.!]*$", re.I)
_DAY_BEFORE = re.compile(rf"{_LEAD}remind me (?:the|a) (?:day|night|week) before(?: (?:it|that))?[?.!]*$", re.I)
#: "My chemistry exam is on 29 December": the reminder is about the exam, not the whole line.
_THING = re.compile(r"^(?P<x>(?:my|the|our) .{2,60}?) (?:is|are|starts?|begins?|opens?|closes?)\b", re.I)


def last_act(history: list[dict] | None, now: datetime) -> tuple[str, dict] | None:
    """(the sentence, the act it reads as) of the last thing asked, the yes or no to its card passed over."""
    turns = list(history or [])
    while turns and consent.says(str(turns[-1].get("question") or "")):
        turns.pop()
    if not turns:
        return None
    said = " ".join(str(turns[-1].get("question") or "").split())
    #: "and the wifi one too" is itself an act by the one before it.
    said = _resaid(said, turns[:-1], now) or said
    parsed = commands.read_typed(said, now) if said else None
    return (said, parsed) if parsed else None


def _resaid(question: str, history: list[dict], now: datetime) -> str | None:
    """The act on "the wifi one", in the last act's own words, else None."""
    found = _ALSO.match(question)
    if not found or not (found["too"] or _ALSO_CUE.match(question)):
        return None
    act = last_act(history, now)
    about = str((act[1] if act else {}).get("about") or "")
    if not about or not act[1].get("single"):
        return None
    note = re.sub(r" one$", " note", found["x"], flags=re.I)
    said, swaps = re.subn(rf"\b(?:(?:the|my) )?{re.escape(about)} note\b", lambda _m: note, act[0], count=1, flags=re.I)
    return said if swaps else None


def _by_name(question: str, act: dict, now: datetime) -> str | None:
    """"delete it" about the note, "there" about the category, "to it" about the map the last act named."""
    kind = act.get("intent")
    question = re.sub(r"\s+(?:instead|then|now)[.!]*$", "", question, flags=re.I)
    if kind == "create_category" and (there := _THERE.match(question)):
        return f"{there['act']} to {act['name']}"
    if kind == "make_map" and (node := _NODE_TO_IT.match(question)):
        return f"add the node {node['t']} to the {act['title']} mind map"
    if not (act.get("about") and act.get("single")) or not (commands.read(question, now) or {}).get("these"):
        return None
    return re.sub(r"\b(?:it|that one|this one|that note|this note|the note|that|this)\b", lambda _m: f"the {act['about']} note", question, count=1, flags=re.I)


def _day_before(session: Session, question: str, history: list[dict], note_id: int, now: datetime) -> str | None:
    """"remind me the day before" about the one coming day in the note just made."""
    from tessellate.repo import visible_notes

    rows = visible_notes.by_ids(session, [note_id])
    text = str(rows[0].content or "") if rows else ""
    spans = [s for s in recognise.recognise(text, now=now) if s.kind in ("date", "datetime")]
    ahead = {at.date() for s in spans if (at := recognise.resolve(s.text, now)) and at.date() > now.date()}
    if len(ahead) != 1:
        return None
    thing = _THING.match(text)
    title = study.note_title(text)
    turn = {**history[-1], "answer": "", "frame": {"dates": [next(iter(ahead)).isoformat()]}}
    about = f"remind me about {thing['x'][0].lower() + thing['x'][1:] if thing else f'the {title} note'}"
    named = re.sub(r"^remind me", lambda _m: about, re.sub(_LEAD, "", question, flags=re.I), flags=re.I)
    return follow_dates.read(named, [*history[:-1], turn], now, None)[0]


def read(session: Session, question: str, history: list[dict] | None, now: datetime) -> tuple[str, int | None] | None:
    """(the sentence `question` stands for, the note to answer from or None), or None when it leans on no act."""
    said, now = " ".join((question or "").split()), now.replace(tzinfo=None)
    if not said or not history or len(said) > 120:
        return None
    note_id = frame_refs.framed_note(history)
    act = last_act(history, now)
    if act is None:
        return None
    if note_id is not None and _ON_IT.match(said):
        return "what does this note say?", note_id
    if note_id is not None and _DAY_BEFORE.match(said):
        found = _day_before(session, said, history, note_id, now)
        return (found, None) if found else None
    again = _resaid(said, history, now) or (_by_name(said, act[1], now) if note_id is None or act[1].get("intent") == "make_map" else None)
    return (again, None) if again else None
