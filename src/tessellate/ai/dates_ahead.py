"""The days your notes name that are still to come, with nobody set to remind you of them.

"Passport expires 3 March 2027" is stored as a date the day it is written (`entry_dates`) and then waits on the
Timeline, where nobody looks at next March until it is next March. The Reminders page lists such days under the
reminders and offers one press to be reminded. By rule, no model, and it never makes a reminder by itself.

What it leaves out: a day whose note already has a reminder for it, one you said "Not this one" to, a ticked line, a
promise since kept, a day a later note moved or called off, and what `repo.timeline.dates_from` leaves out (private notes above all).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import moved_on, promises, question_noise, reminder_parser, repeats_noted, study, warm_reads
from tessellate.ai.recognise_repeats import turn_words
from tessellate.core import afterunlock, clock, config, ring_times, text_memo
from tessellate.core.sentence_end import LINE_MARK, SENTENCE_END
from tessellate.repo import address_book
from tessellate.repo import reminders as reminder_repo
from tessellate.repo import timeline as timeline_repo
from tessellate.search import own_vocabulary

#: Comes round every year, so its reminder does too.
YEARLY_RULE = "FREQ=YEARLY"
#: Not what is held for it: "Priya's birthday party is on Saturday" is this Saturday's alone.
_YEARLY = re.compile(
    r"\b(?:birthday|anniversary)\b(?!(?:['\u2019]s)?\s+(?:\w+\s+)?(?:part(?:y|ies)|dinner|lunch|brunch|breakfast|tea|drinks|do|bash|meal|"
    r"trip|outing|weekend|picnic|barbecue|bbq|celebrations?|presents?|gifts?|cards?|cake)\b)", re.IGNORECASE)
#: Something to act on before the day: a reminder on the morning a passport runs out is too late to be one.
_RUNS_OUT = re.compile(r"\b(?:expir(?:es|y|ing|e)|renew(?:s|al|ed)?|runs out|(?:lease|contract|warranty|insurance|policy|visa) ends?)\b", re.IGNORECASE)
#: How many days before, the longest that is still ahead.
_LEADS = (30, 7, 1)
_LEAD_MOST = _LEADS[0]
#: A day with a clock is an appointment: its reminder rings this many minutes before as well.
_ALERT_MINUTES = 60
#: What a day leaves hanging on the words before it: "Mum's birthday is", "The deposit is due on".
#: "Remind me on 4 January to ring the dentist": the asking is all that stands before the day, and what for comes after it.
_ASKING_ONLY = re.compile(r"^(?:(?:please|can you|could you)\s+)*(?:remind me|don['\u2019]?t (?:let me )?forget|remember)$", re.IGNORECASE)
_HANGING = re.compile(r"(?:^|(?<![\s,;:(-])[\s,;:(-]+)(?:is|are|on|at|by|the|of|from|for|due|until|till|before|in|this|next)$|(?<![\s,;:(-])[\s,;:(-]+$", re.IGNORECASE)
#: The day is what the clause is about, not when something happens: "what tomorrow needs", "how Friday went".
_ASKED = re.compile(r"\b(?:what|how|whether|why|if)\s+$", re.IGNORECASE)
#: "Passport expires in March" is one phrase to the date reader; its verb is the name's.
_ITS_VERB = re.compile(r"^(?:expir\w+|renews?|ends?|starts?|begins?|opens?) (?=in )", re.IGNORECASE)
_TEXT_MOST = 140


def _line(content: str, phrase: str, start: int) -> tuple[str, int]:
    """The line `phrase` stands on, looked for from `start`, and where it was; ("", -1) when the words have moved."""
    at = content.find(phrase, start)
    if at < 0:
        return "", -1
    end = content.find("\n", at)
    return content[content.rfind("\n", 0, at) + 1 : end if end >= 0 else len(content)], at


def _in_front_matter(content: str, at: int) -> bool:
    return content.startswith("---\n") and at < content.find("\n---", 3)


def _plain(line: str) -> str:
    return re.sub(r"[*_`]{1,3}|\[\[|\]\]", "", LINE_MARK.sub("", line, count=1)).strip()


def _sentence(line: str, phrase: str) -> str:
    return next((s for s in re.split(SENTENCE_END + r"\s+", line) if phrase in s), line).strip()


def _name(sentence: str, phrase: str) -> str:
    """The sentence without its day: "Mum's birthday is 14 January" is "Mum's birthday", "I need to send
    it by Friday" is "Send it"."""
    before, _, after = sentence.partition(_ITS_VERB.sub("", phrase))
    said = before
    while (cut := _HANGING.sub("", said)) != said:
        said = cut
    if _ASKING_ONLY.match(said.strip(" .,;:-")):
        said = re.sub(r"^[\s,;:-]*(?:to|about|that)\s+", "", after).strip(" .,;:!?)")
    elif len(said.split()) < 2 and after.strip(" .,;:!?)"):
        said = f"{said} {after.strip(' .,;:!?)')}".strip()
    said = said.strip(" .,;:-")
    return reminder_parser.worded(said) if said else ""


def _rings(day: date, clock_said: bool, at: datetime, early: bool, now: datetime) -> datetime:
    """The person's own wall clock: the time said, or their usual ring time, some days before where that is the point."""
    ring = at if clock_said else datetime.combine(day, ring_times.default_time())
    if early:
        ring = next((sooner for days in _LEADS if (sooner := ring - timedelta(days=days)) > now), ring)
    return ring


def _kept_promises(session: Session) -> set[tuple[int, date]]:
    """The (note, day) of each promise since kept or dropped: "send the quote by Friday", sent on Wednesday."""
    book = promises.ledger(session)
    return {(said.entry_id, said.line.due) for p in book.promises if p.closed for said in p.said if said.line.due}


def _contacts_own(session: Session, item: dict) -> bool:
    """Whether this day is a contact's birthday, said by name: the page has it from the contact already."""
    if item["remind"]["recurring"] != YEARLY_RULE:
        return False
    day, said = date.fromisoformat(item["on"]), item["text"].casefold()
    return any(re.search(rf"\b{re.escape(b['name'].casefold())}\b", said) for b in address_book.birthdays(session, day, day))


def _words(content: str, phrase: str, line: str, at: int, title: str) -> tuple[str, str] | None:
    """What the day is called, and the whole sentence it was said in; None on a ticked line."""
    if _in_front_matter(content, at):
        key = line.split(":", 1)[0].strip()
        named = title if key.lower() == "date" else f"{key.capitalize()}: {title}"
        return named, named
    if (LINE_MARK.match(line).group("box") or " ") != " ":
        return None
    sentence = _sentence(_plain(line), phrase)
    if _ASKED.search(sentence.partition(phrase)[0]):
        return None
    return _name(sentence, phrase) or title, sentence


def _reminder(row, entry_id: int, words: str, sentence: str, now: datetime) -> dict | None:  # noqa: ANN001
    """The reminder offered for the day, as `POST /reminders` takes it; None when its time has gone."""
    wall = now.replace(tzinfo=None)
    timed = row.precision == "minute"
    ring = _rings(row.at.date(), timed, row.at.replace(tzinfo=None), bool(_RUNS_OUT.search(sentence)) and not timed, wall)
    if ring <= wall:
        return None
    alerts = timed and ring - timedelta(minutes=_ALERT_MINUTES) > wall
    return {
        #: Rung early, the words say the day themselves.
        "text": (sentence if ring.date() < row.at.date() else words)[:_TEXT_MOST],
        "due_at": _instant(ring, now),
        "entry_id": entry_id,
        "recurring": YEARLY_RULE if _YEARLY.search(sentence) else "none",
        **({"alert_minutes": _ALERT_MINUTES} if alerts else {}),
    }


class _Said(NamedTuple):
    """What a note says of a day it names: how far into it that was read, its title, and `_words`."""

    read_to: int
    title: str = ""
    named: tuple[str, str] | None = None


#: The days read already: putting the words of one right takes 0.4 ms, and a notebook of 5,000 notes names 2,000 still to come.
_READ = text_memo.Rows(8192)


def _said(entry, phrase: str, start: int) -> _Said:  # noqa: ANN001
    """The day `phrase` looked for from `start`, read once for a note's text while the person's own words are the same."""
    content = entry.content or ""
    at = question_noise.standing()
    key = (at, entry.id, hash(content), phrase, start)
    if at is not None and (kept := _READ.get(key)):
        return kept
    line, place = _line(content, phrase, start)
    if place < 0:
        said = _Said(start)
    else:
        title = study.note_title(content, size=_TEXT_MOST)
        said = _Said(place + len(phrase), title, _words(content, phrase, line, place, title))
    return said if at is None else _READ.put(key, said)


def _one(row, entry, now: datetime, start: int) -> tuple[dict | None, int]:  # noqa: ANN001
    """The day as the page lists it, and how far into the note it was read."""
    read_to, title, named = _said(entry, row.phrase, start)
    remind = _reminder(row, entry.id, *named, now) if named else None
    if remind is None:
        return None, read_to
    return {
        "key": f"date:{entry.id}:{row.at.date().isoformat()}",
        "entry_id": entry.id,
        "note_title": title,
        "text": named[0][:_TEXT_MOST],
        "on": row.at.date().isoformat(),
        "until": row.until.date().isoformat() if row.until else None,
        "precision": row.precision,
        "at": _instant(row.at, now) if row.precision == "minute" else None,
        "repeats": turn_words(remind["recurring"], row.at),
        "remind": remind,
    }, read_to


def _as_left(item: dict, gone) -> bool:  # noqa: ANN001
    """The day's words less what a later note took off it, and the unsure words beside it; False when nothing is left."""
    if gone is None:
        return True
    left = gone.still(item["text"])
    if left is None:
        return False
    if left != item["text"]:
        item["text"] = item["remind"]["text"] = left[:1].upper() + left[1:]
    if gone.doubt:
        item["doubt"] = gone.doubt.rstrip(".")
    return True


def _repeat(said: dict, now: datetime) -> dict:
    """A turn that comes round again ("Rent is due on the 1st of every month"), listed on its next day."""
    entry, due = said["entry"], said["due"]
    alerts = said["clock"] and due - timedelta(minutes=_ALERT_MINUTES) > now.replace(tzinfo=None)
    return {
        "key": said["key"],
        "entry_id": entry.id,
        "note_title": study.note_title(entry.content or "", size=_TEXT_MOST),
        "text": said["text"][:_TEXT_MOST],
        "on": due.date().isoformat(),
        "until": None,
        "precision": "minute" if said["clock"] else "day",
        "at": _instant(due, now) if said["clock"] else None,
        "repeats": turn_words(said["recurring"], due),
        "remind": {
            "text": said["text"][:_TEXT_MOST], "due_at": _instant(due, now), "entry_id": entry.id, "recurring": said["recurring"],
            **({"alert_minutes": _ALERT_MINUTES} if alerts else {}),
        },
    }


def _instant(wall: datetime, now: datetime) -> str:
    """A time on the person's clock as the moment it is, for the page and `POST /reminders`."""
    return wall.replace(tzinfo=now.tzinfo).astimezone(timezone.utc).isoformat()


def _standing(session: Session, rows: list, kept_back: set[str]) -> list:
    """The days no later line has moved or called off, "from 2 March to 9 March" said of a move being the day it landed on."""
    changed = moved_on.ledger(session)
    out = []
    for row, entry in rows:
        change = changed.moved_day(entry.id, row.at.date(), kept_back)
        if change and not changed.holds_more(change):
            continue
        landed = changed.landed.get((entry.id, row.phrase))
        out.append((SimpleNamespace(phrase=row.phrase, at=landed, until=None, precision="day") if landed else row, entry))
    return out


def _rings_for(day: date, phrase: str, due: date, words: str, due_is_named: bool) -> bool:
    """Whether a reminder on the note is this day's: on it, or ahead of it. Ahead of it on another day the note names
    it is that day's ("plumber on the 8th, bulbs by the 12th"), unless its own words say this one."""
    ahead = day - timedelta(days=_LEAD_MOST) <= due < day
    return due == day or (ahead and (not due_is_named or phrase in words))


def _is_set(day: date, phrase: str, notes: tuple[int, ...], reminded: dict, named: set) -> bool:
    """Whether a reminder of one of these notes rings for this day."""
    return any(_rings_for(day, phrase, due, words, (note, due) in named) for note in notes for due, words in reminded.get(note, ()))


def _reminded(session: Session, notes: list[int], now: datetime) -> tuple[dict[int | None, list[tuple[date, str]]], set]:
    """The day and words of each reminder by its note, and the marks of all of them."""
    by_note: dict[int | None, list[tuple[date, str]]] = {}
    seen: set = set()
    for entry_id, due, words in reminder_repo.set_already(session, notes, clock.naive_utc(now)):
        day = config.loaded_users_clock(due).date()
        by_note.setdefault(entry_id, []).append((day, words))
        seen.add((day, words.casefold()))
    return by_note, seen


def _left_out(item: dict, kept_back: set[str], listed: set, on: tuple, gone: dict) -> bool:
    """A day said no to, listed already, or taken away by a later note; a part of its line may still stand."""
    return item["key"] in kept_back or on in listed or not _as_left(item, gone.get(on[0], {}).get(on[1]))


def noted(session: Session, kept_back: set[str], with_repeats: bool = True) -> list[dict]:
    """Every such day, soonest first, one a note a day, and the next turn of what a note says comes round again."""
    now = config.loaded_user_now()
    rows = _standing(session, timeline_repo.dates_from(session, now.replace(tzinfo=None)), kept_back)
    repeats = repeats_noted.noted(session, now, kept_back)
    if not (rows or repeats):
        return []
    #: "Renew the insurance every year on 12 March" names a day as well: listed once, as the repeat.
    listed = {(said["entry"].id, said["due"].date()) for said in repeats} | _kept_promises(session)
    changed = moved_on.ledger(session)
    gone = changed.gone_days(kept_back)
    #: A reminder carried over from the note that first named the day is this day's.
    held_by = {(entry.id, row.at.date()): (entry.id, *changed.moved_here(entry.id, row.at.date(), kept_back)) for row, entry in rows}
    notes = list(set().union(*held_by.values()))
    reminded, seen = _reminded(session, notes, now)
    named = timeline_repo.days_named(session, notes)
    out: list[dict] = []
    read_to: dict[tuple[int, str], int] = {}
    for row, entry in rows:
        day = row.at.date()
        place = (entry.id, row.phrase)
        item, read_to[place] = _one(row, entry, now, read_to.get(place, 0))
        if item is None or _left_out(item, kept_back, listed, (entry.id, day), gone):
            continue
        if _is_set(day, row.phrase, held_by[entry.id, day], reminded, named):
            continue
        marks = {item["key"], (day, item["text"].casefold())}
        if marks & seen or _contacts_own(session, item):
            continue
        seen |= marks
        out.append(item)
    out.extend(_repeat(said, now) for said in repeats if with_repeats and said["open"])
    return sorted(out, key=lambda item: (item["on"], item["at"] or ""))


def read_ahead(session: Session, turns: afterunlock.Turns) -> None:
    """The days read once after an unlock (`warm_reads`): the first look at Reminders waited for all of them (3 s for
    4,000 days)."""
    own_vocabulary.protected(session)
    read_to: dict[tuple[int, str], int] = {}
    for row, entry in timeline_repo.dates_from(session, config.loaded_user_now().replace(tzinfo=None)):
        place = (entry.id, row.phrase)
        read_to[place] = _said(entry, row.phrase, read_to.get(place, 0)).read_to
        turns.rest()


warm_reads.READERS.append(read_ahead)
