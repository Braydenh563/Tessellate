"""The page on a person before you meet (L-general-8508): what you owe them and they owe you, when you meet next, what
came of the last time, and what is worth raising.

Read with no model from the notes, events and log as they stand, so it says what their own pages say. The private notes
rule holds by where it reads: `people.notes_naming` never hands over a private or binned note, and a locked contact has
no brief. A point of your own is a line of an ordinary note (`entry/points_kept.py`), never in a store of its own.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tessellate.api import routes_entries
from tessellate.ai import promises_read
from tessellate.core import clock, config, sentence_end, task_line
from tessellate.core.database import Entry
from tessellate.entry import editing, meeting_people, meetings, people, people_names, points_kept, properties
from tessellate.entry.manager_text import bare_line, join_blocks
from tessellate.entry.schemas import EntryCreate, EntryUpdate
from tessellate.repo import contacts, content

#: Rows of each on the page: a glance on the way in, not a report.
MOST_OWED = 12
MOST_RAISED = 12
MOST_LATELY = 3
MOST_SAID = 240
#: The notes read for it, newest first: a year of a weekly lesson with room to spare.
NOTES_READ = 120
#: A sentence saying "ask them about it" is not still waiting half a year later; a list kept for them is.
STALE = timedelta(days=180)

_LEAD = r"(?:(?:i|we)(?: (?:must|should|need to|have to|want to|could|can))? |(?:must|should|need to|remember to|don['’]t forget to|to) )?"
#: What is said straight to somebody ("ask Beatriz"), and what is taken up with them ("talk about it with Beatriz").
_TO_THEM = r"(?:ask|tell|show|give|remind|thank|invite|congratulate)"
_WITH_THEM = r"(?:talk|speak|check|discuss|raise|mention|go over|agree|bring|return|suggest)"
_LIST_FOR = re.compile(r"^(?:questions?|points?|things|topics|ideas|notes?|agenda|to (?:raise|ask|discuss|talk))\b.{0,60}\b(?:for|with|to|ask)\s+@?$", re.I)
#: "Get the drill back from Beatriz": theirs to give back, though it is you who asks.
_FROM_THEM = r"(?:get|collect|fetch|pick up|claim|chase|ask for)"


@dataclass
class _Met:
    """One meeting note they were at."""

    id: int
    title: str
    content: str
    at: str
    alone: bool
    starts: datetime
    ends: datetime


def _folded(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


def _own_names(names: list[str], others: list[str]) -> tuple[list[str], list[str]]:
    """Their whole names and first names that are nobody else's, the longest first. A contact who is only "Sam" is still
    the Sam a note says; a first name two people have is lent by neither."""
    folded = people_names.folded
    theirs = {folded(n) for n in others}
    shared = theirs | {folded(n.split()[0]) for n in others}
    whole = {n for n in names if folded(n) not in theirs}
    firsts = {n.split()[0] for n in names if folded(n.split()[0]) not in shared} - whole
    return sorted(whole, key=len, reverse=True), sorted(firsts, key=len, reverse=True)


class _Who:
    """How a text names them: by any of their names, or by the first of one, in a note already known to be theirs. A
    name another contact has too is nobody's: "Sam" says neither Sam Lee nor Sam Price."""

    def __init__(self, page: dict, others: Collection[str] = ()) -> None:
        names = [n for n in (page["name"], page.get("entity_name") or "", *page["also_called"]) if n.strip()]
        whole, firsts = _own_names(names, [n for n in others if n.strip()])
        #: The surname after a first name is looked for as it is written; the rest of the pattern does not mind capitals.
        words = [rf"{re.escape(n)}(?!\w)" for n in whole] + [rf"{re.escape(n)}(?!\w)(?!(?-i:{people_names.SURNAME}))" for n in firsts]
        word = "|".join(words) or r"(?!)"
        self.named = re.compile(rf"(?<!\w)@?(?:{word})", re.I)
        self._raise = re.compile(rf"^{_LEAD}(?:{_TO_THEM} @?(?:{word})|{_WITH_THEM}\b.{{0,200}}?\b(?:with|to|for) @?(?:{word}))", re.I)
        self._from = re.compile(rf"^{_LEAD}{_FROM_THEM}\b.*\bfrom @?(?:{word})", re.I)
        self.known = _known([*whole, *firsts])

    def is_owner(self, item: dict) -> bool:
        """Whether an action's `@name` is them, read with the surname that may follow it."""
        return bool(self.named.match(item["text"], item["text"].index("@" + item["owner"])))

    def owes(self, text: str, at: datetime, known: frozenset[str]) -> bool | None:
        """Whether a reminder's words leave the next move to them; None when they leave it to somebody else."""
        if self._from.search(text):
            return True
        theirs = [line.who for line in promises_read.read_note(text, at, known | self.known) if line.side == promises_read.THEIRS]
        return any(self.named.fullmatch(who) for who in theirs) or None if theirs else False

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
        _Met(m.id, m.title, m.content, m.starts.isoformat(timespec="minutes") if ":" in m.at else m.at[:10], len(m.attendees) == 1, m.starts, m.ends)
        for m in meeting_people.met(session, page["id"])
    ]


def _over(event, now: datetime) -> bool:  # noqa: ANN001
    """Whether an event is behind you: ticked, or past its end (an hour after it starts, when it names none)."""
    ends = _local(event.end_at, now) if event.end_at else _local(event.due_at, now) + meeting_people.USUAL
    return bool(event.done) or ends < now.replace(tzinfo=None)


def _next(events: list, met: list[_Met], now: datetime) -> dict | None:
    """The first one not over yet, with `on` for one that has begun: its own reminder opens this page as it starts."""
    here = now.replace(tzinfo=None)
    rows = [(m.starts, {"kind": "meeting", "id": m.id, "at": m.at, "text": m.title, "location": ""}) for m in met if m.ends >= here]
    rows += [
        (_local(r.due_at, now), {"kind": "event", "id": r.id, "at": r.due_at.isoformat(), "text": r.text, "location": r.location or ""})
        for r in events
        if r.kind == "event" and not _over(r, now)
    ]
    if not rows:
        return None
    starts, row = min(rows, key=lambda found: found[0])
    return {**row, "on": len(row["at"]) > 10 and starts <= here}


def _meeting_row(met: _Met) -> dict:
    return {
        "kind": "meeting", "id": met.id, "at": met.at, "title": met.title, "said": _cut(meetings.section_text(met.content, meetings.NOTES)),
        "decided": [_cut(row) for row in meetings.section_items(met.content, meetings.DECISIONS)],
        "left": [_cut(item["text"]) for item in meetings.action_items(met.content) if not item["done"]],
    }


def _cut(text: str) -> str:
    text = join_blocks(text, bare_line)
    return text if len(text) <= MOST_SAID else text[: MOST_SAID - 1].rsplit(" ", 1)[0] + "…"


def _key(text: str) -> str:
    """What two spellings of one point share, however long: an agenda keeps less of a line than a note does."""
    return _folded(_cut(text))


def _last(page: dict, events: list, met: list[_Met], now: datetime) -> tuple[dict | None, dict | None]:
    """The newest thing that happened, and the last meeting with notes where that is something older."""
    here = now.replace(tzinfo=None)
    past = [m for m in met if m.ends < here]
    meeting = _meeting_row(past[0]) if past else None
    #: On one day the meeting's notes say more than its event, and a line logged says more than either's name.
    rows = [((past[0].starts.date(), 2), meeting)] if past else []
    for item in page["log"]:
        at = _local(datetime.fromisoformat(item["at"]), now)
        if at <= here:
            rows.append(((at.date(), 1), {"kind": "log", "id": item["id"], "at": item["at"], "title": "", "said": _cut(item["text"]), "decided": [], "left": []}))
            break
    for r in events:
        if r.kind == "event" and _over(r, now):
            rows.append(((_local(r.due_at, now).date(), 0), {"kind": "event", "id": r.id, "at": r.due_at.isoformat(), "title": r.text, "said": "", "decided": [], "left": []}))
            break
    last = max(rows, key=lambda row: row[0])[1] if rows else None
    return last, meeting if last is not meeting else None


def _actions(met: _Met, who: _Who) -> Iterator[tuple[bool, dict]]:
    """`(is it theirs, its row)` for each open action of a meeting that is between the two of you."""
    for item in meetings.action_items(met.content):
        #: Of a room of people, a task with no name on it is not something owed to this one.
        between = who.is_owner(item) if item["owner"] else met.alone
        if item["done"] or not between:
            continue
        text = who.without_owner(item["text"]) if item["owner"] else item["text"]
        row = {"kind": "action", "entry_id": met.id, "line": item["line"], "raw": item["text"], "title": met.title, "at": met.at}
        yield bool(item["owner"]), {**row, "text": _cut(text)}


def _owed(page: dict, events: list, met: list[_Met], who: _Who, now: datetime, known: frozenset[str]) -> tuple[list[dict], list[dict]]:
    """What you owe them, and what they owe you: promises, reminders naming them, and the open actions of your meetings."""
    owe, owed = [], []
    for promise in page["promises"]:
        #: A guess is a question the page itself asks, not something owed.
        if not promise["guess"]:
            row = {**promise, "kind": "promise", "text": promise["what"]}
            (owe if promise["side"] == "mine" else owed).append(row)
    for r in reversed(events):
        if r.kind != "event" and not r.done and (theirs := who.owes(r.text, _local(r.created_at, now), known)) is not None:
            (owed if theirs else owe).append({"kind": "reminder", "id": r.id, "text": r.text, "due": r.due_at.isoformat()})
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
        task, item = task_line.read(line), points_kept.ITEM.match(line)
        if task and task[2] in "xX":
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


def _agendas(met: list[_Met]) -> list[set[str]]:
    """What each meeting's agenda held, folded."""
    return [{_key(meetings.read_point(row)["text"]) for row in meetings.section_items(m.content, meetings.AGENDA)} for m in met]


def _waiting(own: list[Entry], met: list[_Met]) -> list[points_kept.Point]:
    """The points kept for them that no meeting has taken up: each agenda a point was on uses one line of it, so one
    written again after that meeting is waiting again."""
    used = Counter(key for agenda in _agendas(met) for key in agenda)
    waiting = []
    for point in points_kept.points(own):
        used[_key(point.text)] -= 1
        if used[_key(point.text)] < 0:
            waiting.append(point)
    return waiting


def _raise(notes: list[Entry], own: list[Entry], met: list[_Met], owe: list[dict], who: _Who, now: datetime) -> list[dict]:
    """What to bring up: the points kept for them, then the lines of your notes that say so and that have not been on an
    agenda with them already."""
    rows = {
        _key(p.text): {"text": who.without_at(p.text), "entry_id": p.entry.id, "title": contacts.title_of(p.entry), "own": True}
        for p in _waiting(own, met)
    }
    room = max(0, MOST_RAISED - len(rows))
    seen = {*rows, *(_folded(row["text"]) for row in owe)}.union(*_agendas(met))
    here = now.replace(tzinfo=None)
    since = max([here - STALE, *[m.starts for m in met if m.ends < here][:1]])
    found = []
    for entry in notes:
        if meetings.is_meeting(entry.content or ""):
            continue
        for text in _note_points(entry, who, _local(entry.created_at, now) >= since):
            if (key := _key(text)) and key not in seen:
                seen.add(key)
                found.append({"text": _cut(text), "entry_id": entry.id, "title": contacts.title_of(entry), "own": False})
    return [*rows.values(), *found[:room]]


def _others(directory: people.Directory, contact_id: int) -> list[str]:
    """Every name of every other contact."""
    return [name for p in directory.people if p.contact and p.contact != contact_id for name in p.names]


def _known(names: Collection[str]) -> frozenset[str]:
    return frozenset(filter(None, map(promises_read.who_key, names)))


def brief(session: Session, page: dict) -> dict:
    """`page` with its `brief`; nothing in it for a locked contact."""
    empty = {"next": None, "last": None, "meeting": None, "owe": [], "owed": [], "raise": [], "lately": [], "keeps": False}
    if page["locked"]:
        return {**page, "brief": empty}
    contact = contacts.get(session, page["id"])
    directory = people.known(session)
    others = _others(directory, contact.id)
    now, who = config.loaded_user_now(), _Who(page, others)
    #: The notes kept for anybody, and the ones that are for them.
    kept = points_kept.every(session)
    own = points_kept.theirs(kept, directory, contact.id)
    notes = [note for note in people.notes_naming(session, contact) if note.id not in kept][:NOTES_READ]
    events, met = contacts.events_with(session, contact), _meetings(session, page)
    last, meeting = _last(page, events, met, now)
    owe, owed = _owed(page, events, met, who, now, _known(others))
    told = {m.id for m in met} | set(kept)
    return {**page, "brief": {
        "next": _next(events, met, now), "last": last, "meeting": meeting, "owe": owe, "owed": owed,
        "raise": _raise(notes, own, met, owe, who, now),
        "lately": [row for row in page["named_in"] if row["id"] not in told][:MOST_LATELY],
        "keeps": not people.hidden(session, contact),
    }}


# ---- a point of your own ---------------------------------------------------------------------------------------


def _put_back(session: Session, contact: contacts.Contact, entry_id: int | None, line: str) -> dict | None:
    """The note that went to the bin with its last point, as it was: its own number, title and properties."""
    row = session.get(Entry, entry_id) if entry_id is not None else None
    if row is None or not row.is_deleted or row.is_private:
        return None
    content.restore(session, "note", row.id)
    own = [note for note in points_kept.of(session, contact) if note.id == entry_id]
    point = next((p for p in points_kept.points(own) if _key(p.text) == _key(line)), None)
    if point is None:  # no longer theirs, or it does not hold the line: it stays in the bin
        session.rollback()
        return None
    session.commit()
    return {"entry_id": entry_id, "text": point.raw, "title": contacts.title_of(point.entry), "added": True}


def add_point(session: Session, contact: contacts.Contact, text: str, line_at: int | None = None, binned: int | None = None) -> dict:
    """One more line of the note kept for them, made with its first; `added` is False for one waiting there already.
    `line_at` puts back a line where it was, and `binned` the note that went with it (Undo)."""
    if people.hidden(session, contact):
        raise HTTPException(status_code=422, detail="A private contact's name is never written into a note, so nothing was added.")
    line = " ".join(text.split())
    if back := _put_back(session, contact, binned, line):
        return back
    kept = points_kept.of(session, contact)
    there = next((p for p in _waiting(kept, _meetings(session, {"id": contact.id})) if _key(p.text) == _key(line)), None) if kept else None
    #: One that came with a join is the other contact's, and goes back with them.
    own = [note for note in kept if not points_kept.came_with_a_join(note)]
    if there is None and not own:
        made = routes_entries.create_entry(EntryCreate(content=points_kept.new(contact, line)), session)
        return {"entry_id": made.id, "text": line, "title": points_kept.TITLE + contact.name, "added": True}
    note = there.entry if there else own[0]
    if there is None:
        points_kept.add(session, note, line, line_at)
    return {"entry_id": note.id, "text": there.raw if there else line, "title": contacts.title_of(note), "added": there is None}


def drop_point(session: Session, contact: contacts.Contact, entry_id: int, text: str) -> dict:
    """That line taken out again, and the note with its last. Only a note kept for them is touched. Answers what the
    line held, links and marks too, and where it stood, which Undo puts back."""
    own = [note for note in points_kept.of(session, contact) if note.id == entry_id]
    #: The last of them: an earlier one may be what a meeting took up.
    point = next((p for p in reversed(list(points_kept.points(own))) if p.raw == text or _key(p.text) == _key(text)), None)
    if point is None:
        raise HTTPException(status_code=404, detail="That point is no longer in the note.")
    left = points_kept.without(point)
    if left is None:
        routes_entries.delete_entry(entry_id, session, None)
    else:
        editing.update(session, point.entry, EntryUpdate(content=left))
    return {"entry_id": entry_id, "text": point.raw, "line": point.line, "deleted": left is None}
