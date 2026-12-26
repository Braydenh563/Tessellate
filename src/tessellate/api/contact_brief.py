"""The page on a person before you meet (L-general-8508): what you owe them and they owe you, when you meet next, what
came of the last time, and what is worth raising.

Read with no model from the notes, events and log as they stand, so it says what their own pages say. The private notes
rule holds by where it reads: `people.notes_naming` never hands over a private or binned note, and a locked contact has
no brief. A point of your own is kept as a line of an ordinary note, "To raise with <name>", never in a store of its own.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.api import routes_entries
from tessellate.core import clock, config, sentence_end
from tessellate.core.database import Contact, Entry
from tessellate.entry import editing, meeting_people, meetings, people, people_names, properties
from tessellate.entry.manager_text import bare_line, join_blocks
from tessellate.entry.schemas import EntryCreate, EntryUpdate
from tessellate.repo import contacts

#: Rows of each on the page: a glance on the way in, not a report.
MOST_OWED = 12
MOST_RAISED = 12
MOST_LATELY = 3
MOST_SAID = 240
#: The notes read for it, newest first: a year of a weekly lesson with room to spare.
NOTES_READ = 120
#: A sentence saying "ask them about it" is not still waiting half a year later; a list kept for them is.
STALE = timedelta(days=180)
OWN_TITLE = "To raise with "

_LEAD = r"(?:(?:i|we)(?: (?:must|should|need to|have to|want to|could|can))? |(?:must|should|need to|remember to|don['’]t forget to|to) )?"
#: What is said straight to somebody ("ask Beatriz"), and what is taken up with them ("talk about it with Beatriz").
_TO_THEM = r"(?:ask|tell|show|give|remind|thank|invite|congratulate)"
_WITH_THEM = r"(?:talk|speak|check|discuss|raise|mention|go over|agree|bring|return|suggest)"
_LIST_FOR = re.compile(r"^(?:questions?|points?|things|topics|ideas|notes?|agenda|to (?:raise|ask|discuss|talk))\b.{0,60}\b(?:for|with|to|ask)\s+@?$", re.I)
_TASK = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\][ \t]+(.*)$")
_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d{1,3}[.)])[ \t]+(.*)$")
#: What the agenda keeps in brackets after a point's words (`entry/meeting_page.py`), not part of the point.
_POINT_TAIL = re.compile(r" \((?:\d{1,4} ?min|done|took \d{1,4}|, ){1,5}\)$")


@dataclass
class _Met:
    """One meeting note they were at."""

    id: int
    title: str
    content: str
    at: str
    alone: bool


def _folded(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


class _Who:
    """How a text names them: by any of their names, or by the first of one, in a note already known to be theirs."""

    def __init__(self, page: dict) -> None:
        names = [n for n in (page["name"], page.get("entity_name") or "", *page["also_called"]) if n.strip()]
        self.folded = {people_names.folded(n) for n in names}
        self.firsts = {n.split()[0].casefold() for n in names}
        every = sorted({*names, *(n.split()[0] for n in names)}, key=len, reverse=True)
        word = "|".join(map(re.escape, every))
        self.named = re.compile(rf"(?<!\w)@?(?:{word})(?!\w)", re.I)
        self._raise = re.compile(rf"^{_LEAD}(?:{_TO_THEM} @?(?:{word})(?!\w)|{_WITH_THEM}\b.{{0,200}}?\b(?:with|to|for) @?(?:{word})(?!\w))", re.I)

    def is_one(self, name: str) -> bool:
        plain = name.strip().lstrip("@")
        return people_names.folded(plain) in self.folded or plain.casefold() in self.firsts

    def raises(self, sentence: str) -> bool:
        return bool(self._raise.match(sentence)) or (sentence.endswith("?") and bool(self.named.search(sentence)))

    def without_at(self, text: str) -> str:
        return self.named.sub(lambda hit: hit.group().removeprefix("@"), text)

    def without_owner(self, text: str) -> str:
        return " ".join(self.named.sub(lambda hit: "" if hit.group().startswith("@") else hit.group(), text).split())


def _local(moment: datetime, now: datetime) -> datetime:
    return clock.aware_utc(moment).astimezone(now.tzinfo).replace(tzinfo=None)


def _meetings(session: Session, page: dict) -> list[_Met]:
    """The meetings they were at, newest first: the ones their page lists, by the same reading of who was there."""
    return [
        _Met(m.id, m.title, m.content, m.starts.isoformat(timespec="minutes") if ":" in m.at else m.at[:10], len(m.attendees) == 1)
        for m in meeting_people.met(session, page["id"])
    ]


def _ahead(at: str, now: datetime) -> bool:
    when = datetime.fromisoformat(at)
    return when.date() >= now.date() if len(at) <= 10 else when >= now.replace(tzinfo=None)


def _next(events: list, met: list[_Met], now: datetime) -> dict | None:
    rows = [(datetime.fromisoformat(m.at), {"kind": "meeting", "id": m.id, "at": m.at, "text": m.title, "location": ""}) for m in met if _ahead(m.at, now)]
    rows += [
        (_local(r.due_at, now), {"kind": "event", "id": r.id, "at": r.due_at.isoformat(), "text": r.text, "location": r.location or ""})
        for r in events
        if r.kind == "event" and not r.done and _local(r.due_at, now) >= now.replace(tzinfo=None)
    ]
    return min(rows, key=lambda row: row[0])[1] if rows else None


def _meeting_row(met: _Met) -> dict:
    return {
        "kind": "meeting", "id": met.id, "at": met.at, "title": met.title, "said": _cut(meetings.section_text(met.content, meetings.NOTES)),
        "decided": [_cut(row) for row in meetings.section_items(met.content, meetings.DECISIONS)],
        "left": [_cut(item["text"]) for item in meetings.action_items(met.content) if not item["done"]],
    }


def _cut(text: str) -> str:
    text = join_blocks(text, bare_line)
    return text if len(text) <= MOST_SAID else text[: MOST_SAID - 1].rsplit(" ", 1)[0] + "…"


def _last(page: dict, events: list, met: list[_Met], now: datetime) -> tuple[dict | None, dict | None]:
    """The newest thing that happened, and the last meeting with notes where that is something older."""
    here = now.replace(tzinfo=None)
    past = [m for m in met if not _ahead(m.at, now)]
    meeting = _meeting_row(past[0]) if past else None
    #: On one day the meeting's notes say more than its event, and a line logged says more than either's name.
    rows = [((datetime.fromisoformat(past[0].at).date(), 2), meeting)] if past else []
    for item in page["log"]:
        at = _local(datetime.fromisoformat(item["at"]), now)
        if at <= here:
            rows.append(((at.date(), 1), {"kind": "log", "id": item["id"], "at": item["at"], "title": "", "said": _cut(item["text"]), "decided": [], "left": []}))
            break
    for r in events:
        if r.kind == "event" and _local(r.end_at or r.due_at, now) < here:
            rows.append(((_local(r.due_at, now).date(), 0), {"kind": "event", "id": r.id, "at": r.due_at.isoformat(), "title": r.text, "said": "", "decided": [], "left": []}))
            break
    last = max(rows, key=lambda row: row[0])[1] if rows else None
    return last, meeting if last is not meeting else None


def _actions(met: _Met, who: _Who) -> Iterator[tuple[bool, dict]]:
    """`(is it theirs, its row)` for each open action of a meeting that is between the two of you."""
    for item in meetings.action_items(met.content):
        #: Of a room of people, a task with no name on it is not something owed to this one.
        between = who.is_one(item["owner"]) if item["owner"] else met.alone
        if item["done"] or not between:
            continue
        text = who.without_owner(item["text"]) if item["owner"] else item["text"]
        row = {"kind": "action", "entry_id": met.id, "line": item["line"], "raw": item["text"], "title": met.title, "at": met.at}
        yield bool(item["owner"]), {**row, "text": _cut(text)}


def _owed(page: dict, events: list, met: list[_Met], who: _Who) -> tuple[list[dict], list[dict]]:
    """What you owe them, and what they owe you: promises, reminders naming them, and the open actions of your meetings."""
    owe, owed = [], []
    for promise in page["promises"]:
        #: A guess is a question the page itself asks, not something owed.
        if not promise["guess"]:
            row = {**promise, "kind": "promise", "text": promise["what"]}
            (owe if promise["side"] == "mine" else owed).append(row)
    owe += [
        {"kind": "reminder", "id": r.id, "text": r.text, "due": r.due_at.isoformat()}
        for r in reversed(events) if r.kind != "event" and not r.done
    ]
    #: An action item with a name on it is a promise too, which has its day, and whose Done ticks the box in the note.
    said = {(row["entry_id"], _folded(row["quote"])) for row in page["promises"]}
    for theirs, row in (found for m in met for found in _actions(m, who)):
        if (row["entry_id"], _folded(row["raw"])) not in said:
            (owed if theirs else owe).append(row)
    return _once(owe)[:MOST_OWED], _once(owed)[:MOST_OWED]


def _once(rows: list[dict]) -> list[dict]:
    return list({_folded(row["text"]): row for row in reversed(rows)}.values())[::-1]


def _note_points(entry: Entry, who: _Who, sentences_too: bool) -> list[str]:
    """The lines of one note worth raising with them: its whole list when it is a list for them, else what says so."""
    body = properties.strip(entry.content or "")
    title = contacts.title_of(entry)
    hit = who.named.search(title)
    listed = bool(hit and _LIST_FOR.match(title[: hit.start()].strip() + " ") and not title[hit.end() :].strip(" .:"))
    found = []
    for line in body.splitlines():
        task, item = _TASK.match(line), _ITEM.match(line)
        if task and task[1] in "xX":
            continue
        words = who.without_at(bare_line(line))
        if listed:
            if item and words:
                found.append(words)
        elif task:
            found += [words] if who.raises(words) else []
        elif sentences_too:
            found += [s for s in sentence_end.sentences(words) if who.raises(s)]
    return found


def _raise(notes: list[Entry], met: list[_Met], owe: list[dict], who: _Who, now: datetime) -> list[dict]:
    """What to bring up: lines of your notes that say so, but for those that have been on an agenda with them already."""
    seen = {_folded(_POINT_TAIL.sub("", row)) for m in met for row in meetings.section_items(m.content, meetings.AGENDA)}
    seen |= {_folded(row["text"]) for row in owe}
    past = [m for m in met if not _ahead(m.at, now)]
    since = max([now.replace(tzinfo=None) - STALE, *([datetime.fromisoformat(past[0].at)] if past else [])])
    rows = []
    for entry in notes:
        if meetings.is_meeting(entry.content or ""):
            continue
        for text in _note_points(entry, who, _local(entry.created_at, now) >= since):
            if (key := _folded(text)) and key not in seen:
                seen.add(key)
                rows.append({"text": _cut(text), "entry_id": entry.id, "title": contacts.title_of(entry), "own": contacts.title_of(entry).startswith(OWN_TITLE)})
    return rows[:MOST_RAISED]


def brief(session: Session, page: dict) -> dict:
    """`page` with its `brief`; nothing in it for a locked contact."""
    empty = {"next": None, "last": None, "meeting": None, "owe": [], "owed": [], "raise": [], "lately": []}
    if page["locked"]:
        return {**page, "brief": empty}
    contact = contacts.get(session, page["id"])
    now, who = config.loaded_user_now(), _Who(page)
    notes = people.notes_naming(session, contact)[:NOTES_READ]
    events, met = contacts.events_with(session, contact), _meetings(session, page)
    last, meeting = _last(page, events, met, now)
    owe, owed = _owed(page, events, met, who)
    told = {m.id for m in met}
    return {**page, "brief": {
        "next": _next(events, met, now), "last": last, "meeting": meeting, "owe": owe, "owed": owed,
        "raise": _raise(notes, met, owe, who, now),
        "lately": [row for row in page["named_in"] if row["id"] not in told and not row["title"].startswith(OWN_TITLE)][:MOST_LATELY],
    }}


# ---- a point of your own ---------------------------------------------------------------------------------------


def _own_note(session: Session, contact: Contact) -> Entry | None:
    title = OWN_TITLE + contact.name
    return next((n for n in people.notes_naming(session, contact) if contacts.title_of(n) == title), None)


def add_point(session: Session, contact: Contact, text: str) -> dict:
    """One more line of the note kept for them, made with its first."""
    if contact.is_private:
        raise HTTPException(status_code=422, detail="A private contact's name is never written into a note, so nothing was added.")
    line = "- " + " ".join(text.split())
    note = _own_note(session, contact)
    if note is None:
        made = routes_entries.create_entry(EntryCreate(content=f"# {OWN_TITLE}{contact.name}\n\n{line}"), session)
        return {"entry_id": made.id, "text": line[2:], "created": True}
    editing.update(session, note, EntryUpdate(content=f"{(note.content or '').rstrip()}\n{line}"))
    return {"entry_id": note.id, "text": line[2:], "created": False}


def drop_point(session: Session, contact: Contact, entry_id: int, text: str) -> dict:
    """That line taken out again, and the note with its last. Only the note kept for them is touched."""
    note = _own_note(session, contact)
    lines = (note.content or "").splitlines() if note is not None and note.id == entry_id else []
    at = next((i for i, line in enumerate(lines) if (item := _ITEM.match(line)) and _folded(item[1]) == _folded(text)), None)
    if at is None:
        raise HTTPException(status_code=404, detail="That point is no longer in the note.")
    left = [*lines[:at], *lines[at + 1 :]]
    if not any(line.strip() for line in left[1:]):
        routes_entries.delete_entry(entry_id, session, None)
        return {"entry_id": entry_id, "deleted": True}
    editing.update(session, note, EntryUpdate(content="\n".join(left)))
    return {"entry_id": entry_id, "deleted": False}
