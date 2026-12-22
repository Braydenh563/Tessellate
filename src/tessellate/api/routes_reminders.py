"""Reminders: create, list, tick off, delete.

Local-only: the browser fires the notification while the app is open;
nothing runs in the cloud.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile

from tessellate.api import paging, reminder_events, typed_line
from tessellate.api.downloads import attachment_headers
from tessellate.api.reminder_calendar import complete_or_refuse, ics_fold, reject_if_off_the_calendar
from tessellate.api.reminder_detail_schemas import DetailEdit, DetailIn
from tessellate.api.schemas import not_blank
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session
from typing import Annotated, Literal
from urllib.parse import quote, urlencode

from tessellate.ai import adapt_answers_use, event_times, recognise as rec
from tessellate.ai import recognise_reminders, reminder_detail
from tessellate.ai.recognise_repeats import rule_words
from tessellate.core import activity, clock, deps, ics_import, reminder_token, textdecode
from tessellate.core.config import loaded_users_clock, on_users_clock
from tessellate.core.database import PRIVATE_SPACES, Entry, utcnow
from tessellate.core.deps import get_session
from tessellate.entry import private_space
from tessellate.entry.manager import log_action
from tessellate.entry.manager_text import extract_title, plain_label, readable_content
from tessellate.entry.properties import strip as strip_properties
from tessellate.repo import content as content_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import reminders as reminder_repo
from tessellate.repo.reminders import PRIVATE_REMINDER

router = APIRouter(prefix="/reminders", tags=["reminders"])
#: The one route outside the unlock gate: a notification's Done and Snooze,
#: which act with a token scoped to that reminder (`core/reminder_token.py`),
#: not a session. Included without `locked` in app.py; the reason is in
#: `tests/test_every_route_is_locked.py`'s open list.
open_router = APIRouter(prefix="/reminders", tags=["reminders"])

#: What Snooze on a notification moves the time on by.
NOTIFICATION_SNOOZE = timedelta(minutes=10)

Priority = Literal["low", "normal", "high"]
#: The three words, or a rule the reader keeps as itself (every weekday,
#: every 2 weeks, the last Friday of the month: TIMELINE_PLAN 11 row 8).
Recurring = Annotated[
    str,
    Field(max_length=80, pattern=r"^(?:none|daily|weekly|monthly|" + recognise_reminders.STORED_RULE.pattern + r")$"),
]
#: Up to thirty days ahead, in minutes.
AlertMinutes = Annotated[int, Field(ge=1, le=43200)]


class ReminderCreate(DetailIn):
    text: str = Field(min_length=1, max_length=500)
    due_at: datetime
    entry_id: int | None = None
    #: A document instead of a note (row 15); never both.
    document_id: int | None = None
    priority: Priority = "normal"
    recurring: Recurring = "none"
    alert_minutes: AlertMinutes | None = None
    #: Undo's door (INBOX 537): a deleted reminder made again as it was, its
    #: due time in the past and its done mark included, which the past-date
    #: rule below otherwise refuses.
    restore: bool = False
    done: bool = False

    @model_validator(mode="after")
    def _text_is_not_blank(self) -> "ReminderCreate":
        #: Undo brings a reminder back as it was, a blank one made before the
        #: rule included; only a new one is held to it.
        if not self.restore:
            not_blank(self.text, "reminder")
        return self


class MagicAddBody(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    # Minutes east of UTC, as the browser reports it. "Tomorrow evening" has to
    # be resolved against the user's clock, not the server's: without this the
    # model was told the time in UTC and every relative time landed hours out.
    tz_offset_minutes: int | None = Field(default=None, ge=-840, le=840)
    #: The note the words were selected in, so the reminder links back to it
    #: (the owner, 2026-10-27: a selection in a note becomes a reminder).
    entry_id: int | None = None
    #: The browser's language: "3/4" is 4 March where the month comes first, as Quick add reads it.
    locale: str | None = Field(default=None, max_length=16)


class ReminderUpdate(DetailEdit):
    text: str | None = Field(default=None, min_length=1, max_length=500)
    due_at: datetime | None = None
    done: bool | None = None
    priority: Priority | None = None
    recurring: Recurring | None = None
    #: 0 clears the alert (None leaves it as it is).
    alert_minutes: int | None = Field(default=None, ge=0, le=43200)
    #: Undo's door for a snooze (WORLD_CLASS_PLAN row 32): the time it goes
    #: back to is the old one, which is usually already past (an overdue
    #: reminder is what gets snoozed), so the past-date rule must not refuse it.
    restore: bool = False
    #: The note it is about: a task moved to another note takes its reminder
    #: with it (`/note-tasks/{id}/to-note`), and Undo and Redo put it back.
    entry_id: int | None = None
    #: A snooze, so the hour it was put off teaches the suggested times (L-chat-2238).
    snoozed: bool = False

    @field_validator("text")
    @classmethod
    def _text_is_not_blank(cls, text: str | None) -> str | None:
        return not_blank(text, "reminder")


def _reject_if_in_the_past(due_at: datetime) -> None:
    """A reminder due before now will never usefully fire, it's either an
    accidental past date (a slipped year, an AM/PM mix-up in the picker) or
    a "reminder" that isn't reminding of anything upcoming. A minute of
    slack covers submit latency and clock skew, not a real mistake.
    """
    now = utcnow()  # the module's one clock, so a test fixes both checks at once
    compare_at = clock.aware_utc(due_at)
    if compare_at < now - timedelta(minutes=1):
        raise HTTPException(
            status_code=422,
            detail="That reminder's due time is in the past. Pick a time that hasn't happened yet.",
        )


def _target(session: Session, reminder) -> tuple[str | None, str | None]:
    """What the reminder is about, as (kind, title): "note", "board", "map"
    or "document", so the row says "Open its board" rather than calling every
    target a note (row 15). (None, None) when it is about nothing, or about
    something since deleted."""
    if reminder.document_id is not None:
        document = documents_repo.find(session, reminder.document_id)
        if document is None or getattr(document, "deleted_at", None) is not None:
            return None, None
        return "document", document.title or "Untitled"
    if reminder.entry_id is None:
        return None, None
    entry = reminder_repo.its_note(session, reminder)
    if entry is None or entry.is_deleted:
        return None, None
    text = strip_properties(readable_content(entry))
    title = extract_title(text) or plain_label(text, 60)
    if entry.is_board:
        from tessellate.api.routes_whiteboard import _board_settings

        kind, _layout = _board_settings(entry)
        return ("map" if kind == "map" else "board"), title
    return "note", title



def _notice(session: Session, reminder) -> dict | None:  # noqa: ANN001
    private = session.info.get(PRIVATE_SPACES)
    if private is None:
        private = private_space.private_space_ids(session)
    return {"text": PRIVATE_REMINDER, "target_title": None} if reminder.workspace_id in private else None


def _to_out(session: Session, reminder) -> dict:
    entry_preview = None
    #: About a private note: the lock screen's list (INBOX 1553) leaves such a reminder out.
    private = False
    target_kind, target_title = _target(session, reminder)
    if reminder.entry_id is not None:
        entry = reminder_repo.its_note(session, reminder)
        private = bool(entry is not None and entry.is_private)
        if entry is not None and not entry.is_deleted:
            # `readable_content`, not the raw column: a private note's
            # `content` is ciphertext at rest, and this preview showed that
            # ciphertext blob (or, once unlocked, otherwise skipped the
            # locked-vault placeholder every other preview surface uses), 
            # the same class of bug as the digest's, just local to this UI
            # rather than sent to a model.
            content = strip_properties(readable_content(entry)).lstrip()
            entry_preview = content if len(content) <= 60 else content[:59] + "…"
    return {
        "id": reminder.id,
        "text": reminder.text,
        "due_at": reminder.due_at.isoformat(),
        "done": reminder.done,
        "entry_id": reminder.entry_id,
        "entry_preview": entry_preview,
        "private": private,
        #: Laid over the row where it is announced (a notification, the toast,
        #: the centre): a private space's reminder without its words or what
        #: it is about (INBOX 1727); null for any other.
        "notice": _notice(session, reminder),
        "document_id": reminder.document_id,
        "target_kind": target_kind,
        "target_title": target_title,
        "priority": reminder.priority,
        "recurring": reminder.recurring,
        "alert_minutes": reminder.alert_minutes,
        "description": reminder.description or "",
        "location": reminder.location or "",
        "people": reminder_detail.people_out(reminder.people),
        "importance": reminder.importance or "normal",
        #: How the repeat and the alert read back, from the reader that read them.
        "repeat_words": _repeat_words(reminder.recurring),
        "alert_words": rec.alert_words(reminder.alert_minutes) if reminder.alert_minutes else None,
        **reminder_events.fields(reminder),
    }


def _repeat_words(recurring: str) -> str | None:
    """"every 2 weeks", "every last Friday of the month": a stored repeat said back."""
    if not recurring or recurring == "none":
        return None
    return recurring if recurring in ("daily", "weekly", "monthly") else rule_words(recurring)


def _existing(session: Session, reminder_id: int):  # noqa: ANN202
    return reminder_repo.get(session, reminder_id)


def _writable(session: Session, reminder_id: int):  # noqa: ANN202
    """A write's row: 404 for none, 409 for one in the bin (`repo/content`)."""
    return content_repo.REMINDERS.writable(session, reminder_id)


#: A page of the reminder list, not a ceiling on how many reminders may
#: exist: `X-Total-Count` says the real size and `offset` reaches the rest,
#: the same shape `GET /entries` uses. 200 because the Reminders tab groups
#: what it gets by due date and a person with more than two hundred live
#: reminders is not reading past the first screen of them; at the measured
#: row cost (about 180 bytes) a page is about 35 KB rather than a response
#: that grows with the table forever (300 rows measured at 52.5 KB).
REMINDERS_PAGE_SIZE = 200
REMINDERS_PAGE_SIZE_MAX = 1000


#: How many notes one reminder-count call may cover, the same ceiling and the
#: same reason as `REFERENCE_COUNT_IDS_MAX` in routes_entries.py: a page of
#: the note list is fifty cards, and anything past this is a report rather
#: than a row of chips.
REMINDER_COUNT_IDS_MAX = 60


def _id_list(ids: str) -> list[int]:
    """The ids in "3, 4,x,5", in their order, once each, up to the cap; an id past SQLite's range names nothing."""
    parts = (part.strip() for part in ids.split(","))
    wanted = dict.fromkeys(int(part) for part in parts if part.isascii() and part.isdigit() and len(part) <= 18)
    return list(wanted)[:REMINDER_COUNT_IDS_MAX]


@router.get("/counts")
def reminder_counts(
    ids: str = Query(default="", description="Comma-separated note ids"),
    include_done: bool = False,
    session: Session = Depends(get_session),
) -> dict:
    """How many live reminders each of these notes has, for one page at once.

    INBOX 309, the owner's second sentence: "or to link reminders to notes".
    The link itself has always existed (`Reminder.entry_id`, and the
    `set_reminder` tool has taken a `note_id` since it was written), and one
    end of it was drawn: a reminder says which note it came from. The other
    end was not. A note that caused three reminders looked exactly like a
    note that caused none, which is the same gap INBOX 246 closed for boards
    and documents, so this is the same shape of answer: one batched count per
    page of cards, never a request per card.

    Done reminders are left out by default. A note whose one reminder was
    ticked off last month is finished with, and a chip that keeps counting it
    is a chip that never goes away.

    A static path declared before `/{reminder_id}` routes so FastAPI, which
    matches in declaration order, does not try "counts" as an int and 422.
    """
    wanted = _id_list(ids)
    if not wanted:
        return {"counts": {}}
    found = reminder_repo.counts_for_notes(session, wanted, include_done=include_done)
    #: Every id asked about is answered for, zeros included: a caller that
    #: caches "this note has none" must be able to tell that from "the
    #: server did not mention it", or it asks again on every render.
    counts = {str(entry_id): 0 for entry_id in wanted}
    for entry_id, count in found.items():
        counts[str(entry_id)] = count
    return {"counts": counts}


@router.get("/now")
def reminders_now(
    ids: str = Query(default="", description="Comma-separated reminder ids"),
    session: Session = Depends(get_session),
) -> list[dict]:
    """Where these reminders stand: done, in the bin, or due at another time. What a card in Ask and a row in the
    bell read, so that one ticked, undone or moved anywhere says the same everywhere (reminder-follow.js)."""
    return reminder_repo.states(session, _id_list(ids))


@router.get("/due")
def reminders_due(session: Session = Depends(get_session)) -> dict:
    """The page's minute look, small: `open`, `next_due_at` and a `stamp` that
    changes whenever the open list the page paints from does. The page asks
    `GET /reminders` only when the stamp moved (audit 1028 K32), so an idle
    notebook costs about a hundred bytes a minute instead of a page of rows.
    A static path, declared before `/{reminder_id}`, as `/counts` is."""
    return reminder_repo.open_stamp(session, REMINDERS_PAGE_SIZE)


# --- .ics export (WORLD_CLASS_PLAN section 17, row 7) --------------------------
#
# The one way a reminder reaches a phone's calendar without a server in the
# middle: a file. Written by hand rather than with a library, because the
# format is small and the rules a calendar app is strict about are few and
# all here: CRLF line ends, lines folded at 75 octets (bytes, so a folded
# line never splits a UTF-8 character), backslash, `;`, `,` and newlines escaped, times
# in UTC with a `Z`, and a UID that stays the same across exports so a second
# import updates the event instead of duplicating it.

_ICS_PRIORITY = {"high": 1, "normal": 5, "low": 9}
_ICS_RRULE = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY"}


def _ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def _ics_time(value: datetime) -> str:
    moment = clock.aware_utc(value)
    return moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _event_details(session: Session, reminder) -> str:
    """The note's opening as an event's description, or "". A private note's
    words never leave in a file or a link: the calendar gets the reminder's
    own text and nothing of the note behind it."""
    if reminder.entry_id is None:
        return ""
    entry = reminder_repo.its_note(session, reminder)
    if entry is None or entry.is_deleted or entry.is_private:
        return ""
    return " ".join(readable_content(entry).split())[:280]


def _ics_span(reminder) -> list[str]:
    """When it is. Whole days are written as days, whose end is the day after (RFC 5545 3.6.1), so another calendar draws them so."""
    end = reminder.end_at if reminder.kind == "event" else None
    if end:
        first, till = (loaded_users_clock(at).replace(tzinfo=None) for at in (reminder.due_at, end))
        if event_times.whole_day(first, till):
            return [f"DTSTART;VALUE=DATE:{first:%Y%m%d}", f"DTEND;VALUE=DATE:{till + timedelta(days=1):%Y%m%d}"]
    return [f"DTSTART:{_ics_time(reminder.due_at)}", f"DTEND:{_ics_time(end or reminder.due_at + timedelta(minutes=15))}"]


def _ics_event(session: Session, reminder, stamp: str) -> list[str]:
    lines = [
        "BEGIN:VEVENT",
        f"UID:reminder-{reminder.id}@memorymap.local",
        f"DTSTAMP:{stamp}",
        *_ics_span(reminder),
        f"SUMMARY:{_ics_text(reminder.text)}",
        # The import tells an event's real end from a reminder's 15 minute stand-in by this (L-timeline-1720).
        f"X-TESSELLATE-KIND:{(reminder.kind or 'reminder').upper()}",
        f"PRIORITY:{_ICS_PRIORITY.get(reminder.priority, 5)}",
    ]
    opening = " ".join(filter(None, (reminder.description, _event_details(session, reminder))))
    if opening:
        lines.append(f"DESCRIPTION:{_ics_text(opening)}")
    if reminder.location:
        lines.append(f"LOCATION:{_ics_text(reminder.location)}")
    rule = _ICS_RRULE.get(reminder.recurring)
    if rule:
        lines.append(f"RRULE:FREQ={rule}")
    elif reminder.recurring.startswith("FREQ="):
        lines.append(f"RRULE:{reminder.recurring}")
    if reminder.done:
        lines.append("STATUS:COMPLETED")
    lines += [
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_ics_text(reminder.text)}",
        f"TRIGGER:-PT{reminder.alert_minutes}M" if reminder.alert_minutes else "TRIGGER:PT0M",
        "END:VALARM",
        "END:VEVENT",
    ]
    return lines


def _ics_response(session: Session, reminders: list, filename: str) -> Response:
    stamp = _ics_time(utcnow())
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Tessellate//Reminders//EN", "CALSCALE:GREGORIAN"]
    for reminder in reminders:
        lines += _ics_event(session, reminder, stamp)
    lines.append("END:VCALENDAR")
    body = "".join(ics_fold(line) for line in lines)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/calendar; charset=utf-8",
        headers=attachment_headers(filename),
    )


@router.get("/export.ics")
def export_ics(include_done: bool = False, session: Session = Depends(get_session)) -> Response:
    """Every reminder in this space as one calendar file; ticked-off ones
    only when asked, since a calendar is for what is coming."""
    rows = reminder_repo.every(session, include_done=include_done)
    return _ics_response(session, rows, "tessellate-reminders.ics")


@router.get("/{reminder_id}")
def one_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """One reminder or event whole: the calendar's card reads the one that was pressed, done ones included."""
    return _to_out(session, _existing(session, reminder_id))


@router.get("/{reminder_id}/export.ics")
def export_one_ics(reminder_id: int, session: Session = Depends(get_session)) -> Response:
    """One reminder as a calendar file."""
    reminder = _existing(session, reminder_id)
    return _ics_response(session, [reminder], f"reminder-{reminder.id}.ics")


@router.get("/{reminder_id}/calendar-links")
def calendar_links(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """Where "Add to Google Calendar" and "Add to Outlook" open: the provider's
    add-event page with this reminder filled in. Only addresses are built here;
    the browser opens one when the person presses the item, so nothing is sent
    before then. **The title only** (L-general-993, the owner): an address goes
    to a third party and into its history, so the note's text is not in it; the
    .ics file, saved here, keeps its description (`_event_details`)."""
    reminder = _existing(session, reminder_id)
    end = reminder.end_at or reminder.due_at + timedelta(minutes=15)
    google = {
        "action": "TEMPLATE",
        "text": reminder.text,
        "dates": f"{_ics_time(reminder.due_at)}/{_ics_time(end)}",
    }
    rule = _ICS_RRULE.get(reminder.recurring)
    if rule:
        google["recur"] = f"RRULE:FREQ={rule}"
    elif reminder.recurring.startswith("FREQ="):
        google["recur"] = f"RRULE:{reminder.recurring}"
    outlook = {
        "path": "/calendar/action/compose",
        "rru": "addevent",
        "subject": reminder.text,
        "startdt": _outlook_time(reminder.due_at),
        "enddt": _outlook_time(end),
    }
    return {
        "google": f"https://calendar.google.com/calendar/render?{urlencode(google, quote_via=quote)}",
        "outlook": f"https://outlook.live.com/calendar/0/deeplink/compose?{urlencode(outlook, quote_via=quote)}",
    }


def _outlook_time(value: datetime) -> str:
    """Outlook's deep link reads ISO 8601 with its separators."""
    moment = clock.aware_utc(value)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- .ics import (TIMELINE_PLAN section 9, decision 17) -----------------------
#
# The way back in: a calendar file becomes reminders, one bad event reported
# and the rest kept (`core/ics_import.py` reads it). An event this app wrote
# (its UID names the reminder) updates that reminder, so exporting and
# importing the same file twice never doubles anything.


def _past_and_open(event: ics_import.IcsReminder) -> bool:
    """A one-off event already gone by that was never ticked off: a calendar
    archive's history, not something to be reminded of."""
    return not event.done and event.recurring == "none" and (event.event_end or event.due_at).replace(tzinfo=timezone.utc) < utcnow() - timedelta(minutes=1)


#: A plain `def`, run in the threadpool: the parse and one row per event ran
#: on the event loop and froze every request and stream for the length of a
#: big calendar (audit 1028 K17).
@router.post("/import.ics")
def import_ics(
    file: UploadFile = File(...),
    tz_offset_minutes: int = Form(default=0, ge=-840, le=840),
    session: Session = Depends(get_session),
) -> dict:
    """Reminders from a calendar file, with what was skipped and why."""
    raw = file.file.read(ics_import.MAX_BYTES + 1)
    if len(raw) > ics_import.MAX_BYTES:
        raise HTTPException(status_code=413, detail="That calendar file is over 2 MB. Export only the reminders and try again.")
    text = textdecode.decode(raw)[0]
    if "BEGIN:VCALENDAR" not in text.upper():
        raise HTTPException(status_code=422, detail="That is not a calendar (.ics) file.")
    reading = ics_import.read(text, tz_offset_minutes)
    added: list[int] = []
    updated: list[int] = []
    skipped = list(reading.skipped)
    with activity.track("import", "Importing a calendar", stoppable=False):
        for event in reading.events:
            if _past_and_open(event):
                skipped.append({"line": event.line, "text": event.text, "reason": f"line {event.line}: already past"})
                continue
            verb, reminder = reminder_repo.import_event(session, event)
            (added if verb == "added" else updated).append(reminder.id)
    if added or updated:
        log_action(session, "created", "reminder", added[0] if added else updated[0], f"imported {len(added)}, updated {len(updated)}")
    session.commit()
    return {"added": added, "updated": updated, "skipped": sorted(skipped, key=lambda row: row["line"])}


@router.get("")
def list_reminders(
    response: Response,
    limit: int = Query(default=REMINDERS_PAGE_SIZE, ge=1, le=REMINDERS_PAGE_SIZE_MAX),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    entry_id: int | None = Query(default=None, description="Only this note's reminders"),
    document_id: int | None = Query(default=None, description="Only this document's reminders"),
    include_done: bool = True,
    only_done: bool = Query(default=False, description="Only the ticked-off ones (the Done section pages on this)"),
    due_within_days: int | None = Query(default=None, ge=0, le=3650, description="Only reminders due within this many days (overdue ones included)"),
    q: str | None = Query(default=None, max_length=200, description="Only reminders whose words, details, place or people hold every word"),
    newest: bool = Query(default=False, description="The last ticked off first, instead of the soonest due first"),
    session: Session = Depends(get_session),
) -> list[dict]:
    """A page of reminders, soonest first; the frontend groups them.

    `limit`/`offset` page the list and `X-Total-Count` gives the real size
    regardless of the page, so a caller knows when it has everything. The id
    is the tiebreaker on `due_at` so two reminders due at the same minute
    cannot swap places between one page and the next, which is how a paged
    list silently drops a row.

    `entry_id` narrows it to one note's reminders (INBOX 309). The filter is
    in SQL and `X-Total-Count` counts the same filtered set, because a total
    that answers a different question from the rows is worse than no total:
    the Reminders tab pages on it.
    """
    offset = paging.start(cursor, offset)
    due_before = utcnow().replace(tzinfo=None) + timedelta(days=due_within_days) if due_within_days is not None else None
    rows, total = reminder_repo.page(
        session, limit=limit, offset=offset, entry_id=entry_id, document_id=document_id,
        include_done=include_done, only_done=only_done, due_before=due_before, q=q, newest=newest,
    )
    response.headers["X-Total-Count"] = str(total)
    paging.finish(response, offset, limit, total)
    return [_to_out(session, r) for r in rows]


@router.post("", status_code=201)
def create_reminder(body: ReminderCreate, session: Session = Depends(get_session)) -> dict:
    reject_if_off_the_calendar(body.due_at)
    reminder_events.check(body.kind, body.due_at, body.end_at)
    #: A logged event may already be over (a contact you had); only a reminder must lie ahead.
    if not body.restore and body.kind != "event":
        _reject_if_in_the_past(body.due_at)
    if body.entry_id is not None and body.document_id is not None:
        raise HTTPException(status_code=422, detail="A reminder is about a note or a document, not both.")
    if body.entry_id is not None:
        deps.get_or_404(session, Entry, body.entry_id, "That note could not be found.")
    if body.document_id is not None:
        document = documents_repo.find(session, body.document_id)
        if document is None or getattr(document, "deleted_at", None) is not None:
            raise HTTPException(status_code=404, detail="That document could not be found.")
    twin = reminder_repo.twin(session, body.text, body.due_at)
    reminder = reminder_repo.create(
        session,
        text=body.text,
        due_at=body.due_at,
        entry_id=body.entry_id,
        document_id=body.document_id,
        priority=body.priority,
        recurring=body.recurring,
        alert_minutes=body.alert_minutes,
        done=(body.restore and body.done) or (body.kind == "event" and reminder_events.has_ended(body.due_at, body.end_at, utcnow())),
        **reminder_detail.stored(body.model_dump()),
        **reminder_events.stored(body.kind, body.end_at),
    )
    session.commit()
    return {**_to_out(session, reminder), "duplicate": twin is not None}


class WhenBody(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    tz_offset_minutes: int | None = Field(default=None, ge=-840, le=840)
    #: The field takes no day after today (the Statistics page's dates): "1 june" is the last one, not the next.
    past: bool = False


@router.post("/when")
def read_when(body: WhenBody) -> dict:
    """A typed date or time ("next friday", "3pm") as wall-clock parts.

    The date and time pickers' typed entry (UI_MODERNISATION_PLAN Phase 12
    decision 5): `ai/when` reads it with no model, on the person's clock, and
    nothing is made. 422 when the words are not a time.
    """
    from tessellate.ai import reminder_parser, when

    zone = timezone(timedelta(minutes=body.tz_offset_minutes or 0))
    #: The slips first: "tomorow 3pm" as typed is 3pm today.
    said, now = reminder_parser.heard(body.text), utcnow().astimezone(zone)
    if body.past:
        day = when.last_day(said, now)
        if day and day > now.date():
            raise HTTPException(status_code=422, detail="That day is still to come.")
        if day:
            return {"date": day.isoformat(), "time": ""}
    at = None if body.past else when.resolve(said, now)
    if at is None:
        raise HTTPException(status_code=422, detail="I couldn't read a date or time from that.")
    if at.tzinfo is not None:
        at = at.astimezone(zone)
    return {"date": at.strftime("%Y-%m-%d"), "time": at.strftime("%H:%M")}


class SuggestBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    tz_offset_minutes: int | None = Field(default=None, ge=-840, le=840)


@router.post("/suggest")
def suggest_reminder(body: SuggestBody) -> dict:
    """The reminder a chat message reads as, or `{"suggestion": null}`.

    Makes nothing: the chat shows a chip from this and a press on it posts to
    `POST /reminders`. Rules only (`ai/reminder_suggest`), on the person's
    clock, so "on Friday" is their Friday."""
    from tessellate.ai import reminder_suggest

    now = _their_clock(body.tz_offset_minutes)
    found = reminder_suggest.suggest(body.text, now)
    if found is None:
        return {"suggestion": None}
    due = found["due_at"]
    if due.tzinfo is None:
        due = due.replace(tzinfo=now.tzinfo)
    return {
        "suggestion": {
            "text": found["text"],
            "due_at": due.astimezone(timezone.utc).isoformat(),
            "priority": found.get("priority", "normal"),
            "recurring": found.get("recurring", "none"),
            "alert_minutes": found.get("alert_minutes"),
            "guess": bool(found.get("guess")),
        }
    }


def _their_clock(offset_minutes: int | None) -> datetime:
    """Now on the person's clock: the zone the browser reported to Settings, when its offset now is the one sent here, so
    "1 April at 9am" said in a London December is nine in summer time; else the offset alone, or UTC with neither."""
    now, zone = utcnow(), timezone(timedelta(minutes=offset_minutes or 0))
    local = on_users_clock(deps.peek_config(), now, zone)
    return local if offset_minutes is None or local.utcoffset() == zone.utcoffset(None) else now.astimezone(zone)


#: What a sentence with no time the rules or the model can read is answered with.
UNREAD_TIME = "I couldn't read a time from that. Try \u201ctomorrow at 5pm\u201d or \u201cin 20 minutes\u201d, or use the form."


def _said_reminder(body: MagicAddBody, now: datetime) -> dict:
    """The sentence as a reminder, by rule and then by the model for what no rule reads; a question or an answer already
    past is a 422, and nothing is saved."""
    from tessellate.ai import reminder_parser

    parsed = reminder_parser.read_by_rule(body.text, now, body.locale, pair=True)
    if parsed is None:
        ollama = deps.get_ollama()
        if not ollama.is_running():
            raise HTTPException(status_code=503, detail=UNREAD_TIME)
        if reminder_parser.says_no_time(body.text):
            raise HTTPException(status_code=422, detail=UNREAD_TIME)
        parsed = reminder_parser.parse_reminder(body.text, ollama, deps.get_model_manager(), now)
        parsed["text"] = reminder_parser.worded(parsed["text"])
    if parsed.get("ask"):
        raise HTTPException(status_code=422, detail=parsed["ask"])
    return parsed


@router.post("/parse", status_code=201)
def magic_add_reminder(body: MagicAddBody, session: Session = Depends(get_session)) -> dict:
    """Magic Add: parse natural language into a reminder and create it.

    The time is read by rules first ("in 20 minutes", then `ai/when`'s
    wall-clock phrases), with no model; the model is asked only for what
    neither reads, and a 503 when it is off points the user at the form.
    Two reminders in one sentence are both made: the first, with the second
    as `also`.
    """
    if body.entry_id is not None:
        deps.get_or_404(session, Entry, body.entry_id, "That note could not be found.")
    #: A clock that carries its real zone, never local time labelled UTC: a model that answers with an offset of its own is
    #: then answering the same question ("in half an hour" was once put out by the person's whole offset).
    now = _their_clock(body.tz_offset_minutes)
    with typed_line.minding(session, body.text):
        parsed = _said_reminder(body, now)
    made = []
    for one in filter(None, (parsed, parsed.get("also"))):
        #: A time with no zone is the person's own wall clock, as asked.
        due_at = one["due_at"] if one["due_at"].tzinfo else one["due_at"].replace(tzinfo=now.tzinfo)
        _reject_if_in_the_past(due_at)
        made.append(reminder_repo.create(
            session, text=one["text"], due_at=due_at.astimezone(timezone.utc), priority=one["priority"],
            # "water the plants every tuesday" repeats (engine probe: it was saved once, as "Water the plants every").
            recurring=one.get("recurring", "none"), alert_minutes=one.get("alert_minutes"), entry_id=body.entry_id,
        ))
    session.commit()
    first, *rest = (_to_out(session, reminder) for reminder in made)
    return {**first, "also": rest[0]} if rest else first


class LinesBody(MagicAddBody):
    save: bool = False


@router.post("/lines")
def add_lines(body: LinesBody, session: Session = Depends(get_session)) -> dict:
    """A reminder on each line of a many-line box (L-general-4709). Without `save` nothing is made: `lines` says what
    each one reads as, or why it cannot, so they are listed before saving. With `save`, all of them or none."""
    now = _their_clock(body.tz_offset_minutes)
    lines = []
    for said in filter(None, (line.strip() for line in body.text.split("\n"))):
        try:
            one = _said_reminder(body.model_copy(update={"text": said}), now)
            due_at = one["due_at"] if one["due_at"].tzinfo else one["due_at"].replace(tzinfo=now.tzinfo)
            _reject_if_in_the_past(due_at)
        except HTTPException as exc:
            lines.append({"said": said, "error": exc.detail})
            continue
        lines.append({"said": said, "text": one["text"], "due_at": due_at.astimezone(timezone.utc), "priority": one["priority"],
                      "recurring": one.get("recurring", "none"), "alert_minutes": one.get("alert_minutes")})
    if not body.save:
        return {"lines": lines}
    if bad := next((line for line in lines if "error" in line), None):
        raise HTTPException(status_code=422, detail=f"“{bad['said']}”: {bad['error'].rstrip('.')}.")
    made = [reminder_repo.create(session, entry_id=body.entry_id, **{k: v for k, v in line.items() if k != "said"}) for line in lines]
    session.commit()
    return {"lines": lines, "reminders": [_to_out(session, reminder) for reminder in made]}


def _tick_its_task(session: Session, reminder) -> None:
    """A reminder that names a task on its note ticks or unticks it (L-general-992)."""
    from tessellate.api.routes_note_tasks import task_of_reminder

    task_of_reminder(session, reminder)


def _move_start(reminder, body: ReminderUpdate) -> None:
    """A new start. Its own time handed back (the edit form's minute) changes nothing, so a
    rule's chosen day (`repeat_day`) and its seconds stay."""
    if body.due_at is None or not (body.restore or not reminder_events.is_its_own_time(body.due_at, reminder.due_at)):
        return
    if not body.restore and "event" not in (body.kind, reminder.kind):
        _reject_if_in_the_past(body.due_at)
    if clock.naive_utc(body.due_at) != clock.naive_utc(reminder.due_at):
        reminder.repeat_day = None
    reminder_repo.move(reminder, body.due_at)


@router.put("/{reminder_id}")
def update_reminder(
    reminder_id: int,
    body: ReminderUpdate,
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    session: Session = Depends(get_session),
) -> dict:
    reminder = _writable(session, reminder_id)
    if body.text is not None:
        reminder.text = body.text
    if body.entry_id is not None:
        deps.get_or_404(session, Entry, body.entry_id, "That note could not be found.")
        reminder.entry_id, reminder.document_id = body.entry_id, None
    reject_if_off_the_calendar(body.due_at)
    _move_start(reminder, body)
    sent = {name: getattr(body, name) for name in ("kind", "end_at") if name in body.model_fields_set}
    if sent or (body.due_at is not None and reminder.kind == "event"):
        reminder_events.apply_update(reminder, sent, start=reminder.due_at)
    if body.priority is not None:
        reminder.priority = body.priority
    if body.recurring is not None:
        if body.recurring != reminder.recurring:
            reminder.repeat_day = None
        reminder.recurring = body.recurring
    if body.alert_minutes is not None:
        reminder.alert_minutes = body.alert_minutes or None
    for field, value in reminder_detail.stored_edit(body.model_dump(exclude_unset=True)).items():
        setattr(reminder, field, value)
    was_done = reminder.done
    reminder_events.apply_done(session, reminder, body.done, tz_offset_minutes, body.snoozed)
    session.commit()
    if reminder.done != was_done:
        _tick_its_task(session, reminder)
    return _to_out(session, reminder)


@router.post("/{reminder_id}/complete")
def complete_reminder(
    reminder_id: int,
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    expected_due_at: str | None = Query(default=None, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    """Done, or for a repeating reminder its next time: the rule is rolled on
    from the due time (`recognise.next_occurrence`) until it is ahead of now,
    so a weekday reminder ticked on Friday lands on Monday. The rule's days
    are the person's (`tz_offset_minutes`, minutes east of UTC): 9am Monday
    in Auckland is Sunday evening in UTC. The answer keeps the time it was
    due, for the undo. `expected_due_at` is the occurrence the person saw: if
    the rule has moved on since (a double-click, a second tab) the answer is
    409 and nothing rolls, so one occurrence is never skipped. The 409 carries
    the reminder as it is now, so the caller can say where it went."""
    reminder = _writable(session, reminder_id)
    if expected_due_at and not reminder_events.same_instant(expected_due_at, reminder.due_at):
        raise HTTPException(status_code=409, detail={
            "message": "That reminder already moved on. Reload to see it.",
            "reminder": _to_out(session, reminder),
        })
    was = reminder.due_at.isoformat()
    complete_or_refuse(session, reminder, tz_offset_minutes)
    session.commit()
    adapt_answers_use.acted(session, reminder.entry_id, "done", tz_offset_minutes)
    if reminder.done:
        _tick_its_task(session, reminder)
    return {**_to_out(session, reminder), "was_due_at": was}


@router.post("/{reminder_id}/notification-token")
def notification_token(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """A token for this reminder's notification: Done and Snooze for the next
    24 hours, for this reminder only (`core/reminder_token.py`). The page asks
    when it shows the notification and hands the token to the service worker,
    so the person's session token never sits in the notification's data."""
    _existing(session, reminder_id)
    return reminder_token.mint(reminder_id, data_dir=deps.get_config().data_dir)


class NotificationAct(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    action: Literal["done", "snooze"]
    #: Minutes east of UTC, for the next day of a repeating reminder.
    tz_offset_minutes: int = Field(default=0, ge=-840, le=840)


@open_router.post("/{reminder_id}/notification-act")
def act_from_notification(
    reminder_id: int, body: NotificationAct, session: Session = Depends(get_session)
) -> dict:
    """Done or Snooze 10 minutes from a notification, with no session.

    Outside the unlock gate on purpose: the service worker presses it after
    the tab is gone and holds only the scoped token the page asked for
    (`notification_token`). The token is checked **before the reminder is
    looked at**, names this one reminder and these two actions, and expires in
    a day; anything else answers 401 with the same words, so a stranger learns
    nothing about which reminders exist. The answer carries no reminder."""
    if not reminder_token.verify(body.token, reminder_id, body.action, data_dir=deps.get_config().data_dir):
        raise HTTPException(status_code=401, detail="That notification can no longer do this.")
    reminder = _writable(session, reminder_id)
    if body.action == "done":
        complete_or_refuse(session, reminder, body.tz_offset_minutes)
    else:
        reminder_repo.snooze(session, reminder, NOTIFICATION_SNOOZE)
    session.commit()
    adapt_answers_use.acted(session, reminder.entry_id, body.action, body.tz_offset_minutes)
    if reminder.done:
        _tick_its_task(session, reminder)  # as Done in the app does; the answer below carries none of the note
    return {"ok": True, "action": body.action}


@router.delete("/{reminder_id}")
def delete_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """To the recycle bin (WORLD_CLASS_PLAN 5 item 10): hidden, not fired,
    restorable with its id and its target until purged."""
    reminder_repo.move_to_bin(session, _writable(session, reminder_id))
    session.commit()
    return {"deleted": True, "binned": True}


@router.post("/{reminder_id}/restore")
def restore_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    reminder, _was_binned = content_repo.restore(session, "reminder", reminder_id)
    session.commit()
    return _to_out(session, reminder)


@router.delete("/{reminder_id}/purge")
def purge_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """For good; only a binned reminder."""
    reminder_repo.purge(session, reminder_repo.get_any(session, reminder_id))
    session.commit()
    return {"purged": reminder_id}
