"""The notebook on a time axis (roadmap §10B).

Asked for repeatedly, and with more shape each time: *"I want a note timeline
where I can see notes visually by what time they were made. Maybe I can even
group them by events or related places etc."* The axis is time; the **bands**
are what makes it a map of what happened rather than a sorted list.

Two decisions worth knowing:

**A note can appear at a date it was not written on.** §10A resolved the
relative time in note text, "the deadline is next Friday" knows which Friday
- so a note plots at what it is *about* when it says something, and at when it
was written otherwise. That is the whole reason the timeline is more than
`ORDER BY created_at`, and every placed note says which of the two it used so
the view can be honest about it.

**Bands come from what is already stored**, category, tag, or a note thread
(`Entry.parent_id`, §87.6): rather than from an `events` table that does not
exist yet. Grouping by event is still the goal (§10), and this is the shape
it will slot into: one more `group` value.
"""

from __future__ import annotations

import base64
import binascii
from datetime import datetime, time, timedelta
from functools import partial

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, and_, func, or_
from sqlalchemy.orm import Session

from tessellate.ai import day_digest
from tessellate.core import cjk, clock, note_words
from tessellate.core.database import Attachment, Entry, EntryDate, Goal, MediaUpload, utcnow
from tessellate.entry import reminder_events
from tessellate.repo import properties as properties_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import goals as goals_repo
from tessellate.api import timeline_days, timeline_photos, timeline_repeats, timeline_when
from tessellate.api.found_words import FoundWords
from tessellate.repo import reminders as reminder_repo
from tessellate.repo import timeline as timeline_repo
from tessellate.repo import uploads as uploads_repo
from tessellate.core.deps import get_session
from tessellate.entry import manager
from tessellate.entry import manager_purge
from tessellate.entry import manager_text
from tessellate.entry.holds import holds, of_document
from tessellate.entry import properties as note_properties

from tessellate.api.timeline_bands import _bands, _clip
from tessellate.api.timeline_span import SPAN_DIGEST_MAX_DAYS, SPAN_NOTES_MAX, _span_said_in_time

router = APIRouter(prefix="/timeline", tags=["timeline"])

# How the axis is bucketed. Anything longer than a year in days would be a
# scatter of one-note columns; anything shorter than a day is not a thing a
# notebook has enough of.
SCALES = {"day": 1, "week": 7, "month": 30, "year": 365}



#: How many rows one request draws, and the ceiling on asking for more.
#:
#: **This replaced `MAX_NOTES = 1500`, a hard cap with no page after it**
#: (TIMELINE_PLAN decision 9). A notebook past the cap simply lost its older
#: notes off the end of the view, silently and with nothing on screen to say
#: so, because the old timeline was drawn rather than paged: a grid of bands
#: against buckets has no "next". A feed does, so the view asks for a page at a
#: time and fetches the next as the reader reaches the end of this one.
PAGE_SIZE = 300
MAX_PAGE = 1000


def _decode_cursor(cursor: str) -> str:
    return base64.urlsafe_b64decode(cursor.encode()).decode()


#: **What a timeline row can be** (TIMELINE_PLAN.md Phase 4, decision 9). A
#: notebook's day is not only its notes: a document written, a board drawn and
#: a reminder due are all "what was I doing then", and the feed said nothing
#: about any of them. Boards were always here and were always shaped like
#: notes (a board *is* an `Entry`, MINDMAP_PLAN.md §2); documents and reminders
#: are their own tables and join the feed here.
KINDS = ("note", "board", "document", "reminder", "goal", "photo")

#: Which table each kind is read from. Notes and boards share one, which is why
#: the cursor is per *source* rather than per kind: one query serves both.
_SOURCE_OF = {"note": "entry", "board": "entry", "document": "document", "reminder": "reminder", "goal": "goal", "photo": "photo"}
_SOURCES = ("entry", timeline_days.SOURCE, "document", "reminder", "goal", "photo")


def _requested_kinds(kind: str | None) -> tuple[str, ...]:
    """The kinds a caller asked for, or all of them.

    Comma separated rather than repeated (`kind=note&kind=board`) because it is
    what the dock's chips build and what a shared link carries; an unknown name
    is a 422 rather than a silent empty feed, which is the failure that reads as
    "the timeline is broken".
    """
    if not kind:
        return KINDS[:-1]  # pictures are opt-in (timeline_photos)
    asked = tuple(part.strip() for part in kind.split(",") if part.strip())
    unknown = [name for name in asked if name not in KINDS]
    if unknown or not asked:
        raise HTTPException(
            status_code=422, detail=f"Pick one or more of: {', '.join(KINDS)}."
        )
    #: Deduplicated in the declared order, so `kind=board,note` and
    #: `kind=note,board` are the same request and cache the same way.
    return tuple(name for name in KINDS if name in asked)


def _encode_marks(marks: dict[str, tuple[datetime, int]]) -> str:
    """Where each source stopped, as one opaque string.

    **One cursor per source, not one cursor.** The feed is a merge of three
    tables ordered by three different columns, and a single `at|id` pair cannot
    say where a merge stopped: two rows from different tables can share a
    timestamp, and an id means nothing across tables. Each source continues
    from its own last returned row, which makes the next page exactly the rows
    that were left over, with no duplicate and no gap.
    """
    parts = [
        f"{source}:{at.isoformat()}|{row_id}"
        for source, (at, row_id) in sorted(marks.items())
    ]
    return base64.urlsafe_b64encode(";".join(parts).encode()).decode()


def _decode_marks(cursor: str) -> dict[str, tuple[datetime, int]]:
    """The inverse, and tolerant of the single-source cursor this endpoint
    issued before documents and reminders joined the feed: a reader who was
    half way down the page when the app updated keeps their place instead of
    getting a 422 on the next scroll.
    """
    marks: dict[str, tuple[datetime, int]] = {}
    for part in _decode_cursor(cursor).split(";"):
        if not part:
            continue
        head, _, rest = part.partition(":")
        #: An ISO timestamp is full of colons, so the prefix is only a source
        #: name when it actually is one.
        if head in _SOURCES and rest:
            source, body = head, rest
        else:
            source, body = "entry", part
        at_text, _, id_text = body.rpartition("|")
        marks[source] = (datetime.fromisoformat(at_text), int(id_text))
    return marks


def _older_than(column, id_column, mark: tuple[datetime, int] | None):
    """The "strictly after this row in the order" clause for one source."""
    if mark is None:
        return None
    at, row_id = mark
    return or_(column < at, and_(column == at, id_column < row_id))


def _bucket_start(when: datetime, scale: str) -> str:
    """The label of the bucket this moment belongs to."""
    if scale == "day":
        return when.date().isoformat()
    if scale == "week":
        return (when.date() - timedelta(days=when.weekday())).isoformat()
    if scale == "month":
        return when.date().replace(day=1).isoformat()
    return when.date().replace(month=1, day=1).isoformat()


def _place_notes(
    entries: list,
    placed: list[dict],
    scale: str,
    resolved: dict,
    categories: dict,
    spaces: dict,
    links: dict,
    meetings: dict | None = None,
    every: dict | None = None,
    held: dict | None = None,
) -> None:
    """One feed row per note, placed by the date the note is *about*.

    A meeting (INBOX 644) is about its `date:` property, which beats any
    phrase in its text: "by Friday" in an action item is when something is
    due, not when the meeting was.

    Lifted out of `timeline` unchanged (WORLD_CLASS_PLAN A5): the route
    was 346 lines, of which the three row builders were 100. Everything
    this reads was batched into one query per column by the caller, which
    is why they arrive as dicts rather than as a session to ask again.
    """
    for entry in entries:
        meeting = (meetings or {}).get(entry.id)
        mention = meeting or resolved.get(entry.id)
        at = mention.at if mention else entry.created_at
        #: The property block is the note's metadata, not its words: a row
        #: titled "---" over "type: Meeting date: ..." was the preview of
        #: every note of a type (meetings-644 audit, item 5).
        text = note_properties.strip(manager_text.readable_content(entry)).lstrip("\n")
        #: **A mentioned day is a day, not an instant** (audit 2026-10-05,
        #: UX-02). `EntryDate.at` is the writer's own calendar day (and the
        #: clock they said with it, if any), with no zone. Served as
        #: `...T00:00:00+00:00` it was read as UTC midnight, which a browser
        #: west of UTC draws on the evening before: the dentist "on Friday"
        #: sat under Thursday 8:00 PM in New York. So a day row carries the
        #: date alone, and a row whose note said "at 3pm" carries that clock
        #: with no offset; the view groups and draws both as written.
        timed = bool(mention) and mention.precision == "minute"
        if mention:
            when = {
                "at": at.strftime("%Y-%m-%dT%H:%M:%S") if timed else at.date().isoformat(),
                "date": at.date().isoformat(),
                "time": at.strftime("%H:%M") if timed else None,
                "all_day": not timed,
                #: A written range's last day (decision 13): the row sits on
                #: the first and the calendar draws it through to this one.
                "until": until.date().isoformat() if (until := getattr(mention, "until", None)) else None,
            }
        else:
            when = {"at": at.isoformat()}
        placed.append(
            {
                **_holds_field(entry, text, held),
                "id": entry.id,
                #: **Identity across four kinds.** Note 3 and document 3 are
                #: two different things, and a view that keys its rows, its
                #: open state and its keyboard focus on the bare id would put
                #: one of them where the other should be. The id stays (it is
                #: what a row opens); this is what identifies the row.
                "kind": "board" if entry.is_board else "note",
                "key": f"{'board' if entry.is_board else 'note'}:{entry.id}",
                "_at": clock.naive_utc(at),
                **when,
                "bucket": _bucket_start(at, scale),
                # Said out loud so the view can be honest: this note is here
                # because of what it talks about, not when it was typed.
                "placed_by": "meeting" if meeting else "mentioned" if mention else "written",
                #: The other days the note names (the row sits on one): the
                #: calendar draws an "also on" chip there (decision 23).
                **_named_days(text, mention, (every or {}).get(entry.id, {}), when),
                "written_at": entry.created_at.isoformat(),
                "category": categories.get(entry.category_id, manager.UNCATEGORISED),
                "tags": manager.shown_tags(entry),
                # Only read by `_thread_bands` (group=thread): carried for
                # every note regardless of the chosen group so switching to
                # "Thread" never needs a second fetch.
                "parent_id": entry.parent_id,
                "pinned": entry.pinned,
                # The space's own name, not its id: the id is a slug nobody
                # named, and the column has to be readable. It falls back to
                # the id for a space that has been deleted out from under its
                # notes, which is more honest than an empty cell.
                "space": spaces.get(entry.workspace_id, entry.workspace_id),
                # A word count, not a character count: it is the number people
                # think in, and `_clip` has already thrown the characters away.
                "words": note_words.count(text),
                "links": links.get(entry.id, 0),
                "preview": _clip(text),
            }
        )


def _holds_of(session: Session, entries: list) -> tuple[dict, set]:
    """What `_holds_field` reads for a page: its notes' attachments and which pictures are sketches, a query each."""
    attachments = manager_purge.attachments_for_entries_bulk(session, [entry.id for entry in entries])
    return attachments, uploads_repo.sketches_shown(session, (entry.content for entry in entries))


def _holds_field(entry, text: str, held: tuple[dict, set] | None) -> dict:  # noqa: ANN001
    """What a row with no other words says it holds (`entry/holds.py`), left off when nothing; never a private note's."""
    attachments, sketches = held or ({}, set())
    said = "" if entry.is_private else holds(text, attachments.get(entry.id, []), sketches)
    return {"holds": said} if said else {}


def _named_days(text: str, mention, phrases: dict[str, str], when: dict) -> dict:  # noqa: ANN001
    """The words that put a note on its day, and the other days it names (`day: phrase`, in text order), each with the
    line that names it where the title is not that line."""
    placed = when.get("date") or str(when.get("at", ""))[:10]
    lines = {day: _clip(timeline_days.naming_line(text, phrase)) for day, phrase in phrases.items() if day != placed}
    return {
        "also_on": list(lines),
        "also_names": {day: line for day, line in lines.items() if line},
        "phrase": mention.phrase if mention else "",
        "names": _clip(timeline_days.naming_line(text, mention.phrase)) if mention else "",
    }


class _MeetingAt:
    """A meeting's `date:` in the shape `_place_notes` reads a mention in."""

    __slots__ = ("at", "precision", "phrase")

    def __init__(self, at: datetime, timed: bool) -> None:
        self.at = at
        self.precision = "minute" if timed else "day"
        self.phrase = ""


def _meeting_dates(session: Session, entry_ids: list[int]) -> dict[int, _MeetingAt]:
    """Each meeting's own date, from the property index (two queries for
    the page): a note typed Meeting whose `date:` reads as one. The value is
    the writer's wall clock, as a mention's is (UX-02)."""
    return {
        entry_id: _MeetingAt(at, len(value.strip()) > 10)
        for entry_id, (at, value) in properties_repo.meeting_dates(session, entry_ids).items()
    }


def _place_documents(documents_found: list, placed: list[dict], scale: str, spaces: dict, sketches: set) -> None:
    """One feed row per document, placed by when it was started.

    Lifted out of `timeline` unchanged (WORLD_CLASS_PLAN A5). Not by when
    it was last saved: a note plots where it was written, and a document
    that plotted at `updated_at` would walk forwards through the feed every
    time it was opened, which is the one thing a journal must not do.
    """
    placed.extend(
        {
            "id": document.id,
            "kind": "document",
            "key": f"document:{document.id}",
            "_at": clock.naive_utc(document.created_at),
            "at": document.created_at.isoformat(),
            "bucket": _bucket_start(document.created_at, scale),
            "placed_by": "written",
            "phrase": "",
            "written_at": document.created_at.isoformat(),
            "updated_at": document.updated_at.isoformat(),
            "category": "",
            "tags": [],
            "parent_id": None,
            "pinned": False,
            "space": spaces.get(document.workspace_id, document.workspace_id),
            "words": cjk.prose_word_count(document.content),
            "links": 0,
            "preview": preview,
            "title": document.title or "Untitled",
            "file_type": document.file_type,
            **of_document(document, preview, sketches),
        }
        for document in documents_found
        #: A private document keeps its opening line, title or not: skipping it would show one line more.
        for preview in [_clip(_opening_line(document.content or "", "" if document.is_private else document.title or ""))]
    )



def _place_reminders(session: Session, reminders_found: list, placed: list[dict], scale: str, spaces: dict) -> None:
    """One feed row per reminder, placed by the date it is due.

    Lifted out of `timeline` unchanged (WORLD_CLASS_PLAN A5).
    """
    placed.extend(
        {
            "id": reminder.id,
            "kind": "reminder",
            "key": f"reminder:{reminder.id}",
            "_at": clock.naive_utc(reminder.due_at),
            "at": reminder.due_at.isoformat(),
            "bucket": _bucket_start(reminder.due_at, scale),
            #: The same word a note gets when it sits on a date it only
            #: talks about, because it is the same claim: this row is here
            #: for what it is about, not for when it was typed.
            "placed_by": "due",
            "phrase": "",
            "written_at": reminder.created_at.isoformat(),
            "category": "",
            "tags": [],
            "parent_id": None,
            "pinned": False,
            "space": spaces.get(reminder.workspace_id, reminder.workspace_id),
            "words": len((reminder.text or "").split()),
            "links": 0,
            "preview": _clip(reminder.text or ""),
            "title": reminder.text or "Reminder",
            "done": reminder.done,
            "priority": reminder.priority,
            "entry_id": reminder.entry_id,
            **reminder_events.feed_fields(session, reminder),
        }
        for reminder in reminders_found
    )


def _coming(session: Session, scale: str, kinds: tuple, also: bool, window: tuple) -> list[dict]:
    """The coming days of what repeats, as rows (`timeline_repeats`); the calendar's alone (`also`), and none when reminders are not asked for."""
    return timeline_repeats.rows(session, scale, _place_reminders, *window) if also and "reminder" in kinds else []


def _place_goals(goals_found: list, placed: list[dict], scale: str) -> None:
    """One feed row per open goal that has a target day, placed on that day (L-timeline-15). All day,
    like a meeting with no time: the row says `due`, as a reminder does, because it is here for the
    day it is about."""
    for goal, progress, day in goals_found:
        at = datetime.combine(day, time.min)
        left = progress["total"] - progress["done"]
        placed.append(
            {
                "id": goal.id,
                "kind": "goal",
                "key": f"goal:{goal.id}",
                "_at": at,
                "at": at.isoformat(),
                "bucket": _bucket_start(at, scale),
                "placed_by": "due",
                "phrase": "",
                "written_at": goal.created_at.isoformat(),
                "category": "",
                "tags": [],
                "parent_id": None,
                "pinned": False,
                "space": "",
                "words": len(goal.title.split()),
                "links": 0,
                "preview": f"{progress['done']} of {progress['total']} steps done" if progress["total"] else "No steps yet",
                "title": goal.title,
                "done": False,
                "priority": None,
                "entry_id": None,
                "all_day": True,
                "progress": progress,
                "steps_left": left,
            }
        )


def _goal_days_in(session: Session, since, until, on, today_here: str) -> list[tuple]:  # noqa: ANN001
    """The open targeted goals whose day is in the window, by the same rules `_in_range` gives the
    other sources (a goal's day is a date, so the window compares dates)."""
    kept = []
    for goal, progress, day in goals_repo.targeted(session):
        if since is not None and day < since.date():
            continue
        if until is not None and day > until.date():
            continue
        if on and (day.strftime("%m-%d") != on or day.isoformat() == today_here):
            continue
        kept.append((goal, progress, day))
    return kept


def _goal_page(kept: list[tuple], marks: dict, limit: int) -> list[tuple]:
    """The goals source's next `limit + 1` rows, latest target day first, past its mark."""
    mark = marks.get("goal")
    if mark is not None:
        kept = [
            row for row in kept
            if (datetime.combine(row[2], time.min), row[0].id) < mark
        ]
    return sorted(kept, key=lambda row: (row[2], row[0].id), reverse=True)[: limit + 1]


def _marks_from(cursor: str | None) -> dict[str, tuple[datetime, int]]:
    """The page marks a cursor carries, none for the first page; a bad one is a clean 422, not a 500."""
    if not cursor:
        return {}
    try:
        return _decode_marks(cursor)
    except (ValueError, binascii.Error, TypeError):
        raise HTTPException(status_code=422, detail="That page marker is not valid. Reload the timeline and try again.")


def _add_goal_density(goal_days: list[tuple], density: dict) -> None:
    """One tick on each day an open goal is due in the window (`_goal_days_in`)."""
    for _goal, _progress, day in goal_days:
        density[day.isoformat()] = density.get(day.isoformat(), 0) + 1


def _notes_or_boards(query, kinds):  # noqa: ANN001, ANN202
    """A board is an `Entry` with `is_board` set, so "notes only" and "boards only" are one query with a flag."""
    if ("note" in kinds) == ("board" in kinds):
        return query
    return query.where(Entry.is_board.is_("board" in kinds))


@router.get("")
def timeline(
    # Days by default: a month bucket puts a whole month of notes in one
    # column, which is the shape the Timeline exists to break up.
    scale: str = "day",
    group: str = "category",
    # 0 means "everything" (see below) and is a real, used value, the lower
    # bound has to allow it. The upper bound exists because `timedelta(days=…)`
    # raises OverflowError past ~999999999 days, which an unvalidated `days`
    # let straight through as an unhandled 500 instead of a clean 422; ~110
    # years is generously past any real notebook's age.
    days: int = Query(default=365, ge=0, le=40000),
    start: str | None = None,
    end: str | None = None,
    #: One page of rows, and where the last one stopped. Both optional: a
    #: caller that asks for neither gets the first page, which is what every
    #: caller before paging existed was already getting.
    limit: int = PAGE_SIZE,
    cursor: str | None = None,
    #: Which kinds of thing the feed holds (TIMELINE_PLAN decision 9). Comma
    #: separated, omitted for all five.
    kind: str | None = None,
    #: "On this day" (TIMELINE_PLAN section 8): `MM-DD`, what was written on
    #: that calendar day in an earlier month or year, in the reader's own day
    #: (`tz`, minutes east of UTC), today itself left out. The Dashboard's On
    #: this day widget's rule, so the two never disagree.
    on: str | None = Query(default=None, pattern=r"^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$"),
    tz: int = Query(default=0, ge=-840, le=840),
    #: The calendar's window also holds a note that names a date in it as a
    #: second or later date (its row stays on the first; `also_on` lists the
    #: rest), so the grid can show it there too (TIMELINE_PLAN decision 23).
    also: bool = False,
    #: The search box: only what holds the words, as Find finds them (`found_words`).
    q: str = Query(""),
    session: Session = Depends(get_session),
) -> dict:
    """The notebook on a time axis, in bands.

    `scale` buckets the axis (day/week/month/year), `group` chooses the bands
    (category/tag/thread/none), `days` is how far back to look, 0 for
    everything, `kind` is which of notes, boards, documents and reminders the
    feed holds.
    """
    kinds = _requested_kinds(kind)
    _check_params(scale, group, limit)

    words = FoundWords(session, q)
    query = _notes_or_boards(words.among(timeline_repo.visible_notes(), Entry), kinds)  # private text stays out of a view
    since, until = _window(start, end, days)

    shift = f"{tz:+d} minutes"
    today_here = (utcnow() + timedelta(minutes=tz)).date().isoformat()
    in_window = partial(_in_range, since=since, until=until, on=on, shift=shift, today_here=today_here)
    in_range = partial(_found_in_range, in_window, words)

    #: Where each note sits is read once per note, by a join, and not by a
    #: correlated subquery that the window clauses and the density each ran
    #: again for every one of the notebook's notes (`_with_placement`).
    notes = query
    query, mention_at, own_date = _with_placement(notes)
    stands = func.coalesce(own_date, mention_at, Entry.created_at)
    #: The later days a note names (`timeline_days`): the feed's alone, and no part of what was written "on this day".
    has_notes = "note" in kinds or "board" in kinds
    later = timeline_days.later_days(has_notes, (also, on), notes, query, stands, since, until, tz)
    query = _ranged_entries(
        query, in_range, (start, end, on), since, until, tz, also, func.coalesce(own_date, mention_at)
    )

    # The density strip is the whole range, however little of it this page
    # holds: it is the overview a reader drags to get somewhere, so a strip
    # drawn from one page would be a map of the part you can already see. Two
    # columns and no content, so it stays cheap as the notebook grows.
    #: **Only on the first page.** The strip is drawn once, from the answer with no
    #: cursor; a later page's `density` was read by nobody (timeline.js `timelineLoadMore`
    #: and the calendar's fetch both drop it), yet cost the whole range's grouped count
    #: and the document and reminder scans again on every page.
    density = (
        _density(session, query, stands, later)
        if not cursor and has_notes
        else {}
    )

    #: **Where the last page stopped**, one mark per source rather than an
    #: offset: an offset shifts under a note saved while someone is reading,
    #: which shows a row twice or skips one, and a single mark cannot describe
    #: where a merge of three tables got to (see `_encode_marks`).
    marks = _marks_from(cursor)

    found = _source_pages(session, kinds, query, in_range, marks, limit, stands)
    later_found = timeline_days.page(later, session, marks, limit)
    goal_days = _goal_days_in(session, since, until, on, today_here) if "goal" in kinds else []
    goal_days = [row for row in goal_days if words.holds(Goal, row[0].id)]
    goals_found = _goal_page(goal_days, marks, limit)
    found = (*found, goals_found)
    photos_found = timeline_photos.page(session, kinds, marks, limit, (since, until, on, today_here, words))
    found = (*found, photos_found, later_found)
    standing, documents_found, reminders_found = found[:3]
    entries_found, later_found = timeline_days.on_this_page(standing, later_found, limit)
    coming: list = []
    if not cursor:
        coming = [row for row in _coming(session, scale, kinds, also, (since, until, tz)) if words.holds(reminder_repo.Reminder, row["id"])]
        _add_source_density(session, kinds, in_range, density)
        _add_goal_density(goal_days, density)
        timeline_photos.density(session, kinds, (since, until, on, today_here, words), density)

    placed = _placed_rows(session, entries_found, later_found, documents_found, reminders_found, scale)
    _place_goals(goals_found, placed, scale)
    timeline_photos.place(photos_found, placed, scale, _bucket_start)
    placed, has_more, next_cursor = _cut_page(placed, found, marks, limit)

    return {
        "scale": scale,
        "group": group,
        "kinds": list(kinds),
        #: **The rows.** The key said `notes` from the days when the feed held
        #: only notes, and both keys carried the same list for the releases
        #: a cached build might still read `notes` (the plan was to drop it
        #: after 0.3.0). Dropped on 0.3.32 (audit 2026-10-05, ARCH-11): at
        #: 5,000 notes it was 175 KB of the 350 KB page, built and encoded
        #: twice, for a frontend that reads `rows` only.
        "rows": placed,
        #: Bands are a property of notes (a category, a tag, a thread), so they
        #: are counted over the rows that have those and not over the feed.
        "bands": _bands([row for row in placed if row["kind"] in ("note", "board")], group),
        "buckets": sorted({note["bucket"] for note in placed}),
        # Counts per day for the whole range, which the view aggregates to
        # whatever bucket it is drawing: the scale is the reader's choice and
        # can change without asking again.
        "density": density,
        #: **How many rows the whole range holds**, so a header can say
        #: "40 of 1,200" and not "40+". Every row is one tick in `density`
        #: (a note, document or reminder on its day), so the sum is the total;
        #: only the first page has the strip, and a later page leaves it out.
        "total": None if cursor else sum(density.values()),
        #: How many things of every kind and day hold the words, for "all in Find"; null when none were asked for.
        "everywhere": words.everywhere,
        "corrected": words.corrected,
        "notices": words.notices,
        "elsewhere": words.elsewhere(Entry, documents_repo.Document, reminder_repo.Reminder, Goal, *((Attachment, MediaUpload) if "photo" in kinds else ())),
        #: The calendar's own rows, with the first page (`timeline_repeats`).
        "coming": coming,
        "next_cursor": next_cursor,
        "has_more": has_more,
    }


def _check_params(scale: str, group: str, limit: int) -> None:
    if scale not in SCALES:
        raise HTTPException(
            status_code=422, detail=f"Pick one of: {', '.join(SCALES)}."
        )
    if group not in ("category", "tag", "thread", "none"):
        raise HTTPException(
            status_code=422, detail="Pick one of: category, tag, thread, none."
        )

    if limit < 1 or limit > MAX_PAGE:
        raise HTTPException(status_code=422, detail=f"Ask for between 1 and {MAX_PAGE} items at a time.")


def _window(start: str | None, end: str | None, days: int) -> tuple[datetime | None, datetime | None]:
    """**The range, once, applied to each source's own column.** The three
    tables the feed reads are dated by three different columns, so a window
    expressed as an `Entry` clause cannot be reused: it is computed here and
    handed to each query."""
    since: datetime | None = None
    until: datetime | None = None
    if start and end:
        try:
            since = datetime.fromisoformat(start)
            until = datetime.fromisoformat(end)
        except ValueError:
            raise HTTPException(status_code=422, detail="Write the start and end as dates, like 2026-10-04.")
    elif days > 0:
        since = utcnow() - timedelta(days=days)
    return since, until


def _in_range(statement: Select, column, since, until, on, shift: str, today_here: str) -> Select:  # noqa: ANN001
    if since is not None:
        statement = statement.where(column >= since)
    if until is not None:
        statement = statement.where(column <= until)
    if on:
        #: The stored instant moved into the reader's day, then compared
        #: by month and day; today's own rows are not a memory.
        statement = statement.where(
            func.strftime("%m-%d", column, shift) == on,
            func.strftime("%Y-%m-%d", column, shift) != today_here,
        )
    return statement


def _found_in_range(in_window, words: FoundWords, statement: Select, column) -> Select:  # noqa: ANN001
    """A source's statement held to the window and, by the table its day is read from, to the words looked for. A
    note's are applied once, before its day is worked out."""
    return words.among(in_window(statement, column), column.class_)


def _page_of(session: Session, statement: Select, column, id_column, marks: dict, source: str, limit: int) -> list:  # noqa: ANN001
    """One source's next `limit + 1` rows, oldest mark honoured.

    One more than the page, which is how the answer knows whether there is
    a page after this one without a second count query. Taking `limit + 1`
    from *each* source is also what makes the merge correct: the
    newest `limit + 1` rows overall are always inside the union of the
    newest `limit + 1` of each.
    """
    clause = _older_than(column, id_column, marks.get(source))
    if clause is not None:
        statement = statement.where(clause)
    return timeline_repo.page_of(session, statement, column, id_column, limit)


def _source_pages(session: Session, kinds, query: Select, in_range, marks: dict, limit: int, stands) -> tuple[list, list, list]:  # noqa: ANN001
    standing: list[tuple[Entry, datetime]] = []
    if "note" in kinds or "board" in kinds:
        #: Read in the order it is drawn, by where a note stands: read by when it was written, a mark at a day long
        #: past sent the next page over every note between.
        clause = _older_than(stands, Entry.id, marks.get("entry"))
        standing = timeline_repo.standing_page(session, query if clause is None else query.where(clause), stands, limit)

    documents_found: list[documents_repo.Document] = []
    if "document" in kinds:
        documents_found = _page_of(
            session, documents_repo.created_in(in_range), *documents_repo.CREATED, marks, "document", limit
        )

    reminders_found: list = []
    if "reminder" in kinds:
        #: Placed by `due_at`, not by when it was typed: a reminder is *about*
        #: the day it is due, which is the same claim a note makes when it
        #: mentions a date, and the row says so the same way (`placed_by`).
        reminders_found = _page_of(
            session, reminder_repo.due_in(in_range), *reminder_repo.ORDER, marks, "reminder", limit
        )
    return standing, documents_found, reminders_found


def _add_source_density(session: Session, kinds, in_range, density: dict[str, int]) -> None:  # noqa: ANN001
    """The scrubber answers "how much was going on then", so it counts every
    kind the feed is showing rather than only the notes: a week spent
    writing one long document would otherwise read as an empty week.
    Date-only queries, no content, the same shape `_density` itself uses."""
    if "document" in kinds:
        for created in documents_repo.created_days(session, in_range):
            day = created.date().isoformat()
            density[day] = density.get(day, 0) + 1
    if "reminder" in kinds:
        for due in reminder_repo.due_days(session, in_range):
            day = due.isoformat()
            density[day] = density.get(day, 0) + 1


def _dates_of(session: Session, entries: list) -> tuple[dict[int, EntryDate], dict[int, dict[str, str]]]:
    """What each note is *about*, where it said so. One query rather than one
    per note: a timeline over a year of notes would otherwise be hundreds."""
    resolved: dict[int, EntryDate] = {}
    every: dict[int, dict[str, str]] = {}
    if entries:
        for row in timeline_repo.dates_of(session, [entry.id for entry in entries]):
            resolved.setdefault(row.entry_id, row)
            if row.precision not in timeline_repo.LOOSE:
                every.setdefault(row.entry_id, {}).setdefault(row.at.date().isoformat(), row.phrase)
    return resolved, every


def _placed_rows(session: Session, entries_found: list, later: list, documents_found: list, reminders_found: list, scale: str) -> list[dict]:
    entries = list({entry.id: entry for entry in [*entries_found, *(entry for entry, _date in later)]}.values())
    resolved, every = _dates_of(session, entries)

    meetings = _meeting_dates(session, [entry.id for entry in entries])

    categories = manager.bulk_category_names(session, entries)

    # The table view's columns (TIMELINE_PLAN decision 6): which space a note
    # is in, how long it is and how many notes it is joined to. All three are
    # one query each for the whole page rather than one per row, the same
    # batching `resolved` above uses: a timeline over a year of writing is
    # hundreds of rows and this endpoint is drawn on every visit to the tab.
    spaces = timeline_repo.space_names(session)
    links = manager.links_count_bulk(session, [entry.id for entry in entries])

    place = partial(_place_notes, scale=scale, categories=categories, spaces=spaces, links=links, every=every, held=_holds_of(session, entries))
    placed = timeline_days.rows_of(later, place)
    place(entries_found, placed, resolved=resolved, meetings=meetings)

    _place_documents(documents_found, placed, scale, spaces, uploads_repo.sketches_shown(session, (d.content or "" for d in documents_found)))
    _place_reminders(session, reminders_found, placed, scale, spaces)
    return placed


def _cut_page(
    placed: list[dict], found: tuple, marks: dict, limit: int
) -> tuple[list[dict], bool, str | None]:
    """**The merge.** Three sources, each already in order, cut to one page
    here rather than in SQL: a UNION over three tables with three different
    date columns is a query no index helps and one nobody can read."""
    for row in placed:
        row.setdefault("_mark", (_SOURCE_OF[row["kind"]], row["id"]))
    placed.sort(key=lambda row: (row["_at"], row["_mark"][1]), reverse=True)
    #: Every row read is one of `found`, the few never placed included (`timeline_days.on_this_page`).
    has_more = sum(len(rows) for rows in found) > limit
    placed = placed[:limit]

    #: Each source continues from the oldest row of its own that made it into
    #: this page. A source with nothing in the page keeps the mark it came in
    #: with, so it is asked the same question again rather than skipped.
    next_marks = dict(marks)
    for row in placed:
        source, row_id = row["_mark"]
        next_marks[source] = (row["_at"], row_id)
    next_cursor = _encode_marks(next_marks) if has_more and next_marks else None
    for row in placed:
        row.pop("_at", None)
        row.pop("_mark", None)
    return placed, has_more, next_cursor


def _opening_line(text: str, title: str) -> str:
    """A document's one-line preview: the first words after its property block,
    by the rule the day digest quotes by, passing an opening line that only
    repeats the row's title, a heading or not (L-ui-modernisation-6969;
    L-timeline-6600: the preview read "---")."""
    lines = note_properties.strip(text).split("\n")
    name = title.strip(" *_`").casefold()
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        if name and line.strip().lstrip("#").strip(" *_`").casefold() == name:
            lines = lines[index + 1 :]
        break
    return day_digest._first_line("\n".join(lines))  # noqa: SLF001


def _with_placement(query: Select) -> tuple[Select, object, object]:
    """`query` with each note's placement columns joined on.

    Returns the query, a note's first mentioned date (lowest id, the one its row
    sits on) and a meeting's own `date:`, which beats any mention
    (`_meeting_dates`). Both are the lowest-id row of their table for the note,
    joined on once, so the window, the density and the page read a plain
    column: the window alone repeats the placement four times.
    """
    joined, mention = timeline_repo.with_first_mention(query)
    joined, own_date = properties_repo.join_meeting_date(joined, Entry.id)
    return joined, mention.at, own_date


def _ranged_entries(query: Select, in_range, asked: tuple, since, until, tz: int, also: bool, first) -> Select:
    """The notes in range, by where they *sit*: a meeting's own date, else the
    date the note mentions, else when it was written. An explicit window
    (`start` and `end`) and the feed's "last N days" are the same rule, so a
    note about a day this month written years ago is in the feed and the
    calendar alike (TIMELINE_PLAN decision 24). "On this day" (`on`) is a
    question about when things were written, and keeps that meaning."""
    start, end, on = asked
    if on or (since is None and until is None):
        return in_range(query, Entry.created_at)
    return _entries_in_window(query, since, until, tz, also, first)


def _entries_in_window(query: Select, since: datetime | None, until: datetime | None, tz: int, also: bool, first) -> Select:
    """Notes that *sit* in a window (TIMELINE_PLAN section 9).

    A note is in it by the day its row is placed on: a meeting's own date, else
    the date it mentions, else when it was written. Measured on the calendar
    sweep: a day page written in March and titled for today was on the feed's
    today and missing from the calendar's. A mentioned date is the writer's
    wall clock with no zone, so it is compared with the window moved by `tz`.
    A window with one end open (the feed's "last year" has no end) is bounded
    on the other side only.

    `also`: a note that names a date in the window as a later date counts too
    (its row still sits on the first, so the feed never asks for this).
    """
    wall = timedelta(minutes=tz)
    written = [Entry.created_at >= since] if since is not None else []
    written += [Entry.created_at <= until] if until is not None else []
    placed = [first >= since + wall] if since is not None else []
    placed += [first <= until + wall] if until is not None else []
    clauses = [and_(first.is_(None), *written), and_(first.is_not(None), *placed)]
    if also:
        clauses.append(
            timeline_repo.names_a_date_between(
                since + wall if since is not None else None, until + wall if until is not None else None
            )
        )
    return query.where(or_(*clauses))


def _density(session: Session, ranged: Select, stands, later: timeline_days.LaterDays | None) -> dict[str, int]:
    """How much was written on each day of the range, whatever page is loaded.

    It resolves placement the same way the rows do, a note sits on the date it
    talks about where it has one, so the strip and the feed agree about where
    the busy weeks are, and `later`'s rows are counted with them. Counted in SQL
    (audit 2026-10-05, ARCH-11), with no content read: this stays affordable at a size
    where fetching every row would not, which is the whole reason the view is paged.
    """
    return timeline_repo.day_counts(session, ranged, stands, later.counted if later else None)


@router.get("/when")
def range_in_words(
    q: str = Query(default="", max_length=400), tz: int = Query(default=0, ge=-840, le=840), locale: str = Query(default="", max_length=35)
) -> dict:
    """The range a Timeline search says in words, and what is left of it to look for (`timeline_when.said`)."""
    return timeline_when.said(q, tz, locale)


@router.get("/holidays/regions")
def holiday_regions(locale: str = "") -> dict:
    """The locale's country's states and regions for Settings, General, State or region (L-timeline-20); none for a
    country the `holidays` library keeps no subdivisions for."""
    from tessellate.ai.recognise_holidays import country_of, holiday_regions as regions

    country = country_of(locale)
    try:
        found = regions(country)
    except ImportError:
        #: Same as `/holidays` below: no `holidays` package is no regions, labelled, not a 500 (L-general-648).
        return {"country": country, "regions": [], "unavailable": True}
    return {"country": country, "regions": [{"value": f"{country}-{code}", "name": name} for code, name in found]}


@router.get("/holidays")
def public_holidays(start: str, end: str, locale: str = "") -> dict:
    """The public holidays of the locale's country in a range, for the calendar and the agenda (L-timeline-18), its
    state's when the saved State or region is one of that country's (L-timeline-20)."""
    from datetime import date

    from tessellate.ai.recognise_holidays import country_of, public_holidays as in_range, region_subdiv
    from tessellate.core import deps

    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Pick a first day and a last day.") from exc
    if last < first or (last - first).days > 400:
        raise HTTPException(status_code=422, detail="Pick a range of at most a year.")
    country = country_of(locale)
    subdiv = region_subdiv(country, deps.get_config().get_preference("holiday_region", ""))
    try:
        found = in_range(country, first, last, subdiv)
    except ImportError:
        #: The `holidays` package missing (a broken or hand-made install) is no
        #: holidays, labelled, never a 500 on every calendar open (L-ui-modernisation-423).
        return {"country": country, "holidays": [], "unavailable": True}
    return {"country": country, "holidays": [{"day": day.isoformat(), "name": name} for day, name in found]}


@router.get("/digest")
def span_digest(start: str, end: str, session: Session = Depends(get_session)) -> dict:
    """What was written from `start` to `end` (L-timeline-2): the review, said
    by the model when one is running and by the composer (`review_digest.span`)
    otherwise or when the call fails, and the notes in it, oldest first, which
    the sheet lists beside the review (CHAT_PLAN decision 75: both paths)."""
    from datetime import date

    from tessellate.ai import activity, review_digest
    from tessellate.core import deps
    from tessellate.core.config import user_now

    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Pick a first day and a last day.") from exc
    if last < first or (last - first).days >= SPAN_DIGEST_MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"Pick a last day after the first, at most {SPAN_DIGEST_MAX_DAYS} days on.")
    now = user_now(deps.get_config())
    text, notes = review_digest.span(session, first, last, now)
    said = _span_said_in_time(notes, first, last, now)
    return {
        "start": first.isoformat(),
        "end": last.isoformat(),
        "text": said or text,
        "composed": not said,
        "notes": [
            {"id": n["id"], "title": activity._note_name(n["content"]), "day": n["created_at"][:10], "category": n["category"]}
            for n in notes[:SPAN_NOTES_MAX]
        ],
        "more": max(0, len(notes) - SPAN_NOTES_MAX),
    }
