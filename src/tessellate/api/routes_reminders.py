"""Reminders: create, list, tick off, delete.

Local-only: the browser fires the notification while the app is open;
nothing runs in the cloud.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile

from tessellate.api import bounds, library_offers, moved_out, paging, typed_line
from tessellate.entry import reminder_events
from tessellate.api.reminder_calendar import google_once, ics_response, ics_time, link_zone, repeat_rule
from tessellate.entry.reminder_detail_schemas import DetailIn
from tessellate.entry.schemas import not_blank
from tessellate.api.this_computer import this_computer_only
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session
from typing import Annotated, Literal
from urllib.parse import quote, urlencode

from tessellate.ai import adapt_answers_use, dates_ahead, recognise as rec
from tessellate.ai import reminder_detail
from tessellate.ai.recognise_repeats import rule_words
from tessellate.core import activity, clock, companion_events, deps, ics_import, ics_zones, netbind, reminder_feed, reminder_token, ring_times, textdecode
from tessellate.core.config import on_users_clock
from tessellate.core.database import PRIVATE_SPACES, Entry, paper_private, private_step_reminders, utcnow
from tessellate.core.deps import get_session
from tessellate.entry import private_space, reminders
from tessellate.entry.reminders import Priority, Recurring, ReminderUpdate
from tessellate.entry.manager import log_action
from tessellate.entry.manager_text import extract_title, plain_label, readable_content, unpictured
from tessellate.entry.properties import strip as strip_properties
from tessellate.repo import documents as documents_repo
from tessellate.repo import reminders as reminder_repo
from tessellate.repo import spaces as spaces_repo
from tessellate.repo.reminders import PRIVATE_REMINDER

router = APIRouter(prefix="/reminders", tags=["reminders"])
#: The one route outside the unlock gate: a notification's Done and Snooze,
#: which act with a token scoped to that reminder (`core/reminder_token.py`),
#: not a session. Included without `locked` in app.py; the reason is in
#: `tests/test_every_route_is_locked.py`'s open list.
open_router = APIRouter(prefix="/reminders", tags=["reminders"])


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
    #: A copy of, or an undo for, a repeat that keeps another zone.
    repeat_zone: str | None = Field(default=None, max_length=120)
    alert_minutes: AlertMinutes | None = None
    #: Undo's door (INBOX 537): a deleted reminder made again as it was, its
    #: due time in the past and its done mark included, which the past-date
    #: rule below otherwise refuses.
    restore: bool = False
    done: bool = False
    #: Duplicate's door: the reminder this one is a copy of, whose repeat it takes whole (`copy_series`).
    like: int | None = None

    @field_validator("repeat_zone")
    @classmethod
    def _a_zone_this_knows(cls, name: str | None) -> str | None:
        if name and ics_zones.zone_named(name) is None:
            raise ValueError("that time zone is not one this can read")
        return name or None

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


def _to_out(session: Session, reminder, moved: dict[int, dict] | None = None, stepped: set[int] | None = None) -> dict:
    entry_preview = None
    #: About a private note or document: the lock screen's list (INBOX 1553), the pickers and "Ask Atlas" leave
    #: such a reminder out (L-chat-7406).
    private = paper_private(session, reminder.document_id)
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
            content = unpictured(strip_properties(readable_content(entry)).lstrip())
            entry_preview = content if len(content) <= 60 else content[:59] + "…"
    return {
        "id": reminder.id,
        "workspace_id": reminder.workspace_id,
        "text": reminder.text,
        "due_at": reminder.due_at.isoformat(),
        "done": reminder.done,
        "entry_id": reminder.entry_id,
        "entry_preview": entry_preview,
        "private": private or reminder.id in (private_step_reminders(session, [reminder.id]) if stepped is None else stepped),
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
        "repeat_words": _repeat_words(reminder.recurring, reminder.repeat_zone),
        "repeat_zone": reminder.repeat_zone,
        "google_once": google_once(reminder),
        "alert_words": rec.alert_words(reminder.alert_minutes) if reminder.alert_minutes else None,
        **reminder_events.fields(reminder),
        #: A later note moved or called off its day, or says it is done; null for most.
        "moved": (moved_out.for_rows(session, [reminder]) if moved is None else moved).get(reminder.id),
    }


def _repeat_words(recurring: str, zone: str | None) -> str | None:
    """"every 2 weeks", "every last Friday of the month": a stored repeat said back."""
    if not recurring or recurring == "none":
        return None
    words = recurring if recurring in ("daily", "weekly", "monthly") else rule_words(recurring)
    return f"{words}, {ics_zones.zone_words(zone)}" if zone and words else words


def _existing(session: Session, reminder_id: int):  # noqa: ANN202
    return reminder_repo.get(session, reminder_id)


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
    wanted = bounds.id_list(ids, REMINDER_COUNT_IDS_MAX)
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
    return reminder_repo.states(session, bounds.id_list(ids, REMINDER_COUNT_IDS_MAX))


@router.get("/due")
def reminders_due(session: Session = Depends(get_session)) -> dict:
    """The page's minute look, small: `open`, `next_due_at` and a `stamp` that
    changes whenever the open list the page paints from does. The page asks
    `GET /reminders` only when the stamp moved (audit 1028 K32), so an idle
    notebook costs about a hundred bytes a minute instead of a page of rows.
    A static path, declared before `/{reminder_id}`, as `/counts` is."""
    return reminder_repo.open_stamp(session, REMINDERS_PAGE_SIZE)


@router.get("/noted")
def dates_noted(limit: int = Query(default=5, ge=1, le=200), repeats: bool = True, session: Session = Depends(get_session)) -> dict:
    """The days your notes name that are still to come and have no reminder, soonest first, each with the reminder it
    would make (`ai/dates_ahead.py`); `repeats=false` leaves out what comes round again, which would always be this week's. It offers and never creates. A static path, before `/{reminder_id}`."""
    found = dates_ahead.noted(session, set(library_offers.kept_back()), repeats)
    return {"dates": found[:limit], "total": len(found)}


@router.post("/noted/not-now")
def dates_noted_not_now(body: library_offers.NotNow) -> dict:
    """This date is not offered again, or is with `undo`."""
    return library_offers.keep_back(body)


@router.get("/export.ics")
def export_ics(include_done: bool = False, session: Session = Depends(get_session)) -> Response:
    """Every reminder in this space as one calendar file; ticked-off ones
    only when asked, since a calendar is for what is coming."""
    rows = reminder_repo.every(session, include_done=include_done)
    return ics_response(session, rows, "tessellate-reminders.ics")


def _feed_space(session: Session) -> str:
    """The one space a calendar link is for: never "all", never a private one."""
    space = session.info.get("workspace_id") or "default"
    if space == "all":
        raise HTTPException(status_code=422, detail="Pick one space to make its calendar link.")
    if _space_is_private(session, space):
        raise HTTPException(status_code=422, detail="A private space has no calendar link.")
    return space


def _space_is_private(session: Session, space: str) -> bool:
    row = spaces_repo.find(session, space)
    return bool(row is not None and row.is_private)


def _feed_state(session: Session) -> dict:
    config = deps.get_config()
    space = session.info.get("workspace_id") or "default"
    token = "" if space == "all" else reminder_feed.token_for(config, space)
    path = f"/reminders/feed/{token}.ics" if token else ""
    return {"on": bool(token), "path": path, "network": netbind.lan_enabled(config)}


@router.get("/feed", dependencies=[Depends(this_computer_only)])
def feed_link(session: Session = Depends(get_session)) -> dict:
    """This space's calendar link, if it has one (Settings, Other devices)."""
    return _feed_state(session)


@router.post("/feed", dependencies=[Depends(this_computer_only)])
def make_feed_link(session: Session = Depends(get_session)) -> dict:
    """A new calendar link for this space; the one before stops."""
    reminder_feed.renew(deps.get_config(), _feed_space(session))
    return _feed_state(session)


@router.delete("/feed")
def end_feed_link(session: Session = Depends(get_session)) -> dict:
    reminder_feed.revoke(deps.get_config(), session.info.get("workspace_id") or "default")
    return _feed_state(session)


def _keeps_to_itself(session: Session, reminder) -> bool:  # noqa: ANN001
    """A reminder about a private or binned note or document, or of a private goal's step, stays out of a followed
    link whole: its own words are about it."""
    if private_step_reminders(session, [reminder.id]):
        return True
    if reminder.document_id is not None:
        document = documents_repo.find(session, reminder.document_id)
        if document is None or document.is_private or document.deleted_at is not None:
            return True
    if reminder.entry_id is None:
        return False
    entry = reminder_repo.its_note(session, reminder)
    return entry is None or entry.is_deleted or entry.is_private


@open_router.get("/feed/{token}.ics")
def followed_calendar(token: str, session: Session = Depends(deps.get_plain_session)) -> Response:
    """What a calendar app follows: the space's open reminders, without a session.

    Outside the unlock gate because a calendar app cannot sign in: the address
    is the permission (`core/reminder_feed.py`). One 404 for every refusal, so
    it says nothing about which links or spaces exist. No note's words."""
    config = deps.get_config()
    space = reminder_feed.space_of(config, token) if netbind.lan_enabled(config) else ""
    if not space or (space != "default" and spaces_repo.find(session, space) is None) or _space_is_private(session, space):
        raise HTTPException(status_code=404, detail="No calendar here.")
    session.info["workspace_id"] = space
    rows = [r for r in reminder_repo.every(session) if not _keeps_to_itself(session, r)]
    response = ics_response(session, rows, "tessellate-reminders.ics", notes=False)
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/{reminder_id}")
def one_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """One reminder or event whole: the calendar's card reads the one that was pressed, done ones included."""
    return _to_out(session, _existing(session, reminder_id))


@router.get("/{reminder_id}/export.ics")
def export_one_ics(reminder_id: int, session: Session = Depends(get_session)) -> Response:
    """One reminder as a calendar file."""
    reminder = _existing(session, reminder_id)
    return ics_response(session, [reminder], f"reminder-{reminder.id}.ics")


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
        "dates": f"{ics_time(reminder.due_at)}/{ics_time(end)}",
    }
    zone = link_zone(reminder)
    #: A link's times are moments unless the person's zone is named, and then its rule's last day is one too.
    if not google_once(reminder) and (rule := repeat_rule(reminder, zone or timezone.utc)):
        google["recur"] = f"RRULE:{rule}"
        if zone and zone is not timezone.utc:  # that clock and its zone, so the rule's days are its own
            first, last = (clock.aware_utc(at).astimezone(zone) for at in (reminder.due_at, end))
            google |= {"dates": f"{first:%Y%m%dT%H%M%S}/{last:%Y%m%dT%H%M%S}", "ctz": zone.key}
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


def _bring_in(session: Session, event: ics_import.IcsReminder, held: dict, zone) -> tuple[str, object] | tuple[None, str]:  # noqa: ANN001
    """One event of the file as a reminder: ("added" or "updated", it), or (None, why it was left out)."""
    if _past_and_open(event):
        return None, "already past, and its repeat cannot be kept" if event.once else "already past"
    same = reminder_repo.already_here(held, event, zone)
    if same is not None:
        newer = reminder_repo.take_skips(session, same, event, zone)
        return ("updated", newer) if newer else (None, "already here")
    verb, reminder = reminder_repo.import_event(session, event)
    reminder_repo.hold(held, reminder.text, event.due_at, reminder.recurring, reminder.repeat_day, reminder, ics_zones.series_zone(reminder.repeat_zone, zone))
    return verb, reminder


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
        raise HTTPException(status_code=413, detail=f"That calendar file is over {ics_import.MAX_BYTES // 1_000_000} MB. Export only the reminders and try again.")
    text = textdecode.decode(raw)[0]
    if "BEGIN:VCALENDAR" not in text.upper():
        raise HTTPException(status_code=422, detail="That is not a calendar (.ics) file.")
    zone = reminder_repo.their_zone(tz_offset_minutes)
    reading = ics_import.read(text, tz_offset_minutes, zone, utcnow().replace(tzinfo=None))
    added: list = []
    updated: list = []
    skipped = list(reading.skipped)
    with activity.track("import", "Importing a calendar", stoppable=False):
        held = reminder_repo.held_by_words(session, zone)
        for event in reading.events:
            verb, got = _bring_in(session, event, held, zone)
            if verb:
                (added if verb == "added" else updated).append(got)
            else:
                skipped.append({"line": event.line, "text": event.text, "reason": f"line {event.line}: {got}"})
        session.flush()
        added_ids, updated_ids = [r.id for r in added], [r.id for r in updated]
        left_out = {row["line"] for row in skipped}
        once = [
            {"line": e.line, "text": e.text, "reason": f"\"{e.text[:60]}\" comes in once, its repeat cannot be kept"}
            for e in reading.events if e.once and e.line not in left_out
        ]
        if added or updated:
            log_action(session, "created", "reminder", (added_ids or updated_ids)[0], f"imported {len(added_ids)}, updated {len(updated_ids)}")
        #: Saved before the run is: its record is written by its own connection, which would wait out this one's lock.
        session.commit()
    return {"added": added_ids, "updated": updated_ids, "skipped": sorted(skipped, key=lambda row: row["line"]), "once": once}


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
    q: bounds.SearchWords | None = None,  # only reminders whose words, details, place or people hold every word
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
    moved = moved_out.for_rows(session, rows)
    stepped = private_step_reminders(session, [r.id for r in rows])  # read once for the page, not once a row
    held = reminder_repo.abouts(session, rows)  # what the rows are about, so each is read once
    written = [_to_out(session, r, moved, stepped) for r in rows]
    held.clear()  # let go only now: the session forgets what nobody holds
    return written


@router.post("", status_code=201)
def create_reminder(body: ReminderCreate, session: Session = Depends(get_session)) -> dict:
    reminders.reject_if_off_the_calendar(body.due_at)
    reminder_events.check(body.kind, body.due_at, body.end_at)
    #: A logged event may already be over (a contact you had); only a reminder must lie ahead.
    if not body.restore and body.kind != "event":
        reminders.reject_if_in_the_past(body.due_at)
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
        repeat_zone=body.repeat_zone if body.recurring != "none" else None,
        alert_minutes=body.alert_minutes,
        done=(body.restore and body.done) or (body.kind == "event" and reminder_events.has_ended(body.due_at, body.end_at, utcnow())),
        **reminder_detail.stored(body.model_dump()),
        **reminder_events.stored(body.kind, body.end_at),
    )
    if body.like is not None:
        reminder_repo.copy_series(session, reminder, body.like)
    session.commit()
    return {**_to_out(session, reminder), "duplicate": twin is not None}


class WhenBody(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    tz_offset_minutes: int | None = Field(default=None, ge=-840, le=840)
    #: The field takes no day after today (the Statistics page's dates): "1 june" is the last one, not the next.
    past: bool = False
    #: The day the field holds: a clock typed alone ("7am") is that day's.
    day: date | None = None


@router.post("/when")
def read_when(body: WhenBody) -> dict:
    """A typed date or time ("next friday", "3pm") as wall-clock parts.

    The date and time pickers' typed entry (UI_MODERNISATION_PLAN Phase 12
    decision 5): `ai/when` reads it with no model, on the person's clock, and
    nothing is made. 422 when the words are not a time.
    """
    from tessellate.ai import recognise_reminders, reminder_parser, when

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
    if body.day and at.date() != body.day and recognise_reminders.clock_only(said, now):
        on_it = datetime.combine(body.day, at.timetz())
        at = on_it if on_it > now else at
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
        reminders.reject_if_in_the_past(due_at)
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
            reminders.reject_if_in_the_past(due_at)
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


@router.put("/{reminder_id}")
def update_reminder(
    reminder_id: int,
    body: ReminderUpdate,
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    session: Session = Depends(get_session),
) -> dict:
    was_done = reminders.writable(session, reminder_id).done
    reminder = reminders.update(session, reminder_id, body, tz_offset_minutes)
    if body.done and not was_done and not body.restore:  # a tick, not one sent again nor an undo putting it back
        companion_events.record("reminder_done")
    return {**_to_out(session, reminder), "was_done": was_done}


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
    reminder = reminders.writable(session, reminder_id)
    if expected_due_at and not reminder_events.same_instant(expected_due_at, reminder.due_at):
        raise HTTPException(status_code=409, detail={
            "message": "That reminder already moved on. Reload to see it.",
            "reminder": _to_out(session, reminder),
        })
    was, was_done = reminder.due_at.isoformat(), reminder.done
    reminders.complete(session, reminder, tz_offset_minutes)
    if not was_done:
        companion_events.record("reminder_done")
    return {**_to_out(session, reminder), "was_due_at": was, "was_done": was_done}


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
    """Done or Snooze (Settings, "Snooze for") from a notification, with no session.

    Outside the unlock gate on purpose: the service worker presses it after
    the tab is gone and holds only the scoped token the page asked for
    (`notification_token`). The token is checked **before the reminder is
    looked at**, names this one reminder and these two actions, and expires in
    a day; anything else answers 401 with the same words, so a stranger learns
    nothing about which reminders exist. The answer carries no reminder."""
    if not reminder_token.verify(body.token, reminder_id, body.action, data_dir=deps.get_config().data_dir):
        raise HTTPException(status_code=401, detail="That notification can no longer do this.")
    reminder = reminders.writable(session, reminder_id)
    if body.action == "done":
        reminders.complete(session, reminder, body.tz_offset_minutes)  # as Done in the app does
    else:
        reminder_repo.snooze(session, reminder, ring_times.snooze())
        session.commit()
        adapt_answers_use.acted(session, reminder.entry_id, body.action, body.tz_offset_minutes)
    #: The note's id and none of its words: an open page draws that card again.
    return {"ok": True, "action": body.action, **({"entry_id": reminder.entry_id} if reminder.entry_id else {})}


@router.delete("/{reminder_id}")
def delete_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """To the recycle bin (WORLD_CLASS_PLAN 5 item 10): hidden, not fired,
    restorable with its id and its target until purged."""
    reminder_repo.move_to_bin(session, reminders.writable(session, reminder_id))
    session.commit()
    return {"deleted": True, "binned": True}


@router.post("/{reminder_id}/restore")
def restore_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    reminder = reminders.restore(session, reminder_id)
    return _to_out(session, reminder)


@router.delete("/{reminder_id}/purge")
def purge_reminder(reminder_id: int, session: Session = Depends(get_session)) -> dict:
    """For good; only a binned reminder."""
    reminder_repo.purge(session, reminder_repo.get_any(session, reminder_id))
    session.commit()
    return {"purged": reminder_id}
