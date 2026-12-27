"""Reminders: the one place the `reminders` table is read and written (INBOX
1499, row 3a's third resource). A binned reminder is out of every read by the
session's bin floor (`core/database.py`); `get_any` is the bin's own read.
See `repo/__init__.py` for the rules every repository keeps.
"""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.orm import Session

from tessellate.ai import event_times, recognise_holidays, recognise_reminders, recognise_rules, recognise_windows, reminder_detail
from tessellate.core import clock, config, deps, ics_zones
from tessellate.core.database import AuditLog, Document, Entry, Reminder, utcnow
from tessellate.entry import people_names
from tessellate.entry.bin import including_binned
from tessellate.entry.manager import log_action
from tessellate.repo import Conflict, NotFound

MISSING = "That reminder could not be found."

#: The order every list of reminders is read in: soonest first, the id the
#: tiebreaker so two due in the same minute never swap between pages.
ORDER = (Reminder.due_at, Reminder.id)
#: The done ones, the last ticked first; one ticked before `done_at` was kept goes last.
NEWEST_DONE = (Reminder.done_at.is_(None), Reminder.done_at.desc(), Reminder.due_at.desc(), Reminder.id.desc())

#: What a reminder from a private space says, when it fires and in a list (INBOX 1727).
PRIVATE_REMINDER = "A private reminder"
#: The most steps a repeat is walked to reach a time: fifty years of a daily one.
ROLL_STEPS = 20000


def find(session: Session, reminder_id: int) -> Reminder | None:
    return session.get(Reminder, reminder_id)


def by_ids(session: Session, ids: list[int]) -> dict[int, Reminder]:
    """The reminders with these ids, by id; one that is gone is left out."""
    return {r.id: r for r in session.query(Reminder).filter(Reminder.id.in_(ids))}


def states(session: Session, ids: list[int]) -> list[dict]:
    """Where each of these reminders stands now, whatever space is open: a card or a notice stays on
    screen after its space is left. One in a locked private space is left out: nothing is said of it."""
    from tessellate.entry.bin import including_binned

    held = {key: session.info.pop(key) for key in ("workspace_id", "hidden_workspaces") if key in session.info}
    try:
        with including_binned(session):
            rows = by_ids(session, ids)
    finally:
        session.info.update(held)
    unseen = [i for i in ids if i not in rows]
    #: A plain statement is not narrowed to what may be read, so it tells a purged one from a locked one.
    kept = set(session.execute(text("SELECT id FROM reminders")).scalars()) if unseen else set()
    return [
        {"id": r.id, "gone": r.deleted_at is not None, "done": bool(r.done), "due_at": r.due_at, "recurring": r.recurring}
        for r in rows.values()
    ] + [{"id": i, "gone": True, "done": False, "due_at": None, "recurring": None} for i in unseen if i not in kept]


def its_note(session: Session, reminder: Reminder) -> Entry | None:
    """The note a reminder is about, or None (no note, or a missing id).
    Deleted and private notes come back as they are: callers decide."""
    return session.get(Entry, reminder.entry_id) if reminder.entry_id is not None else None


def abouts(session: Session, reminders: list[Reminder]) -> list[Entry | Document]:
    """The notes and documents a page of reminders is about, in one reading of each. Hold the answer while the rows
    are written out: the session keeps only what somebody holds, so each row read its note twice (400 queries a page)."""
    held: list[Entry | Document] = []
    for kind, ids in ((Entry, {r.entry_id for r in reminders}), (Document, {r.document_id for r in reminders})):
        if wanted := ids - {None}:
            held += session.scalars(select(kind).where(kind.id.in_(wanted)))
    return held


def get(session: Session, reminder_id: int) -> Reminder:
    reminder = find(session, reminder_id)
    if reminder is None:
        raise NotFound(MISSING)
    return reminder


def get_any(session: Session, reminder_id: int) -> Reminder:
    """The reminder, binned or not: the bin's restore and purge read this."""
    from tessellate.entry.bin import including_binned

    with including_binned(session):
        reminder = session.get(Reminder, reminder_id)
    if reminder is None:
        raise NotFound(MISSING)
    return reminder


def page(
    session: Session,
    *,
    limit: int,
    offset: int,
    entry_id: int | None = None,
    document_id: int | None = None,
    include_done: bool = True,
    only_done: bool = False,
    due_before: datetime | None = None,
    q: str | None = None,
    newest: bool = False,
) -> tuple[list[Reminder], int]:
    """A page soonest first and the total of the same filtered set: a total
    that answers a different question from the rows is worse than none.
    `q` (L-timeline-1723) matches the words, details, place and people in
    Python, after the read: those columns are sealed for a private owner,
    where a SQL LIKE would compare against ciphertext.
    `newest` is the last ticked first (the group under a short open list)."""
    order = NEWEST_DONE if newest else ORDER
    filters = []
    if entry_id is not None:
        filters.append(Reminder.entry_id == entry_id)
    if document_id is not None:
        filters.append(Reminder.document_id == document_id)
    if only_done:
        filters.append(Reminder.done.is_(True))
    elif not include_done:
        filters.append(Reminder.done.is_(False))
    if due_before is not None:
        filters.append(Reminder.due_at <= due_before)
    if q and q.strip():
        found = [r for r in session.scalars(select(Reminder).where(*filters).order_by(*order)) if matches(r, q)]
        return found[offset : offset + limit], len(found)
    rows = list(session.scalars(select(Reminder).where(*filters).order_by(*order).limit(limit).offset(offset)))
    #: A first page with room left holds them all: nothing to count. (A total on the rows themselves sorts the table.)
    total = len(rows) if not offset and len(rows) < limit else session.scalar(select(func.count(Reminder.id)).where(*filters)) or 0
    return rows, total


def matches(reminder: Reminder, q: str) -> bool:
    """Every word of `q` is somewhere in the reminder's text, details, place or people."""
    people = " ".join(str(p) for p in reminder_detail.people_out(getattr(reminder, "people", "[]")))
    hay = " ".join((reminder.text or "", getattr(reminder, "description", "") or "", getattr(reminder, "location", "") or "", people)).casefold()
    return all(word in hay for word in q.casefold().split())


def every(session: Session, *, include_done: bool = False, limit: int | None = None) -> list[Reminder]:
    """Every reminder soonest first, the ticked-off ones only when asked."""
    statement = select(Reminder).order_by(*ORDER)
    if not include_done:
        statement = statement.where(Reminder.done.is_(False))
    if limit is not None:
        statement = statement.limit(limit)
    return list(session.scalars(statement))


def open_stamp(session: Session, limit: int) -> dict:
    """What the page's once-a-minute look needs to know whether its list is
    still true (audit 1028 K32): how many are open, the soonest, and a stamp
    over the same first `limit` open rows `page` would answer, with the columns
    the badge, the title count, the due timer and an announcement read. Columns
    only, no row objects: this is the cheap question that spares the dear one."""
    rows = session.execute(
        select(
            Reminder.id, Reminder.due_at, Reminder.text, Reminder.alert_minutes, Reminder.priority,
            Reminder.recurring, Reminder.entry_id, Reminder.document_id,
        )
        .where(Reminder.done.is_(False))
        .order_by(*ORDER)
        .limit(limit)
    ).all()
    total = session.scalar(select(func.count(Reminder.id)).where(Reminder.done.is_(False))) or 0
    digest = hashlib.sha1(usedforsecurity=False)
    for row in rows:
        digest.update(repr(tuple(row)).encode("utf-8"))
    return {"open": total, "next_due_at": rows[0].due_at.isoformat() if rows else None, "stamp": digest.hexdigest()[:16]}


def count(session: Session) -> int:
    return session.scalar(select(func.count(Reminder.id))) or 0


def counts_for_notes(session: Session, entry_ids: list[int], *, include_done: bool) -> dict[int, int]:
    """How many reminders each of these notes has, in one query."""
    filters = [Reminder.entry_id.in_(entry_ids)]
    if not include_done:
        filters.append(Reminder.done.is_(False))
    rows = session.execute(
        select(Reminder.entry_id, func.count(Reminder.id)).where(*filters).group_by(Reminder.entry_id)
    ).all()
    return {entry_id: int(n) for entry_id, n in rows if entry_id is not None}


def on_note(session: Session, entry_id: int) -> list[Reminder]:
    return list(session.scalars(select(Reminder).where(Reminder.entry_id == entry_id, Reminder.deleted_at.is_(None))))


def matching(session: Session, clause: Callable, limit: int) -> list[Reminder]:
    """Reminders whose text the caller's clause matches, latest due first;
    `clause` is given the text column (the chat's word match builds it)."""
    return list(session.scalars(select(Reminder).where(clause(Reminder.text)).order_by(Reminder.due_at.desc()).limit(limit)))


def due_in(in_range: Callable):  # noqa: ANN201
    """The statement for reminders placed by their due time, for the
    timeline's paged merge (`in_range` adds its window to a statement)."""
    return in_range(select(Reminder), Reminder.due_at)


def repeats_before(reminder: Reminder, until: datetime) -> bool:
    """An open repeating reminder whose next time is before `until`: its rule may fall in the window."""
    return not reminder.done and reminder.recurring != "none" and clock.naive_utc(reminder.due_at) < until


def runs_into(reminder: Reminder, since: datetime) -> bool:
    """An event that began before `since` and was still on then."""
    return reminder.kind == "event" and bool(reminder.end_at) and clock.naive_utc(reminder.due_at) < since <= clock.naive_utc(reminder.end_at)


def beyond_window(session: Session, since: datetime, until: datetime) -> list[Reminder]:
    """What `repeats_before` or `runs_into` the window, in one read: the calendar asks for both on every page."""
    repeats = and_(Reminder.done.is_(False), Reminder.recurring != "none", Reminder.due_at < until)
    runs = and_(Reminder.kind == "event", Reminder.due_at < since, Reminder.end_at >= since)
    return list(session.scalars(select(Reminder).where(or_(repeats, runs)).order_by(*ORDER)))


def due_days(session: Session, in_range: Callable) -> list[date]:
    """The day each reminder in the window is due, for the timeline's density."""
    return [due.date() for (due,) in session.execute(in_range(select(Reminder.due_at), Reminder.due_at)).all()]


def due_by(session: Session, today: date, limit: int = 10) -> list[dict]:
    """Open reminders due by the end of tomorrow, soonest first, as the
    composer's voice reads them (the dashboard's line, the companion)."""
    due = session.scalars(
        select(Reminder)
        .where(Reminder.done.is_(False), Reminder.due_at <= datetime.combine(today + timedelta(days=1), datetime.max.time()))
        .order_by(Reminder.due_at)
        .limit(limit)
    ).all()
    return [{"id": r.id, "text": r.text, "due_at": r.due_at.date().isoformat(), "due_time": r.due_at.isoformat(), "done": False, "entry_id": r.entry_id, "recurring": r.recurring} for r in due]


def twin(session: Session, text: str, due_at: datetime) -> int | None:
    """An open reminder with the same words at the same time, for the
    "you already have this" warning (made anyway: warn, don't block)."""
    return session.scalar(
        select(Reminder.id)
        .where(
            func.lower(func.trim(Reminder.text)) == text.strip().lower(),
            Reminder.due_at == due_at,
            Reminder.done.is_(False),
        )
        .limit(1)
    )


def people_links(session: Session, names: list[str]) -> list[dict]:
    """Each name with the entity page it names, or None: a case-folded match on an entity's name or alias,
    followed through a merge. Nothing is created: the page exists because a note named the person. Read
    now from the name, never stored beside it."""
    if not names:
        return []
    found = [people_names.holder(session, name) for name in names]
    return [{"name": name, "entity_id": entity.id if entity is not None else None} for name, entity in zip(names, found, strict=True)]


def _keep_the_country(rule: str) -> None:
    """A country named for "except bank holidays" where neither a saved region nor the browser gave one is saved,
    so it is asked once (Settings, General, State or region shows and clears it)."""
    region = rule.partition(";HOLIDAYS=")[2].partition(";")[0]
    if region and not recognise_windows.home_region():
        deps.get_config().set_preference("holiday_region", region)
        recognise_holidays.configure_holiday_region(region)


def create(session: Session, **fields) -> Reminder:
    reminder = Reminder(**fields)
    _keep_the_country(reminder.recurring or "")
    session.add(reminder)
    session.flush()
    log_action(session, "created", "reminder", reminder.id, (reminder.text or "")[:80])
    return reminder


def hold(held: dict, words: str, due: datetime, rule: str, day: int | None, ref, zone) -> None:  # noqa: ANN001
    """One reminder put where `already_here` looks: by its time, and for a series by what all its times share."""
    held.setdefault((words, due), []).append((due, rule, day, ref))
    if rule != "none":
        held.setdefault((words, rule, recognise_rules.phase(rule, event_times.wall(due, zone))), []).append((due, rule, day, ref))


def held_by_words(session: Session, zone) -> dict[tuple, list[tuple]]:  # noqa: ANN001
    """Every live reminder as `already_here` looks one up, read once for a whole calendar file: asked per event it
    was a scan each, minutes for a big file."""
    columns = (Reminder.id, Reminder.text, Reminder.due_at, Reminder.recurring, Reminder.repeat_day, Reminder.repeat_zone)
    held: dict[tuple, list[tuple]] = {}
    for row_id, words, due, rule, day, kept in session.execute(select(*columns).where(Reminder.deleted_at.is_(None))):
        hold(held, words, clock.naive_utc(due), rule, day, row_id, ics_zones.series_zone(kept, zone))
    return held


def already_here(held: dict[tuple, list[tuple]], event, zone):  # noqa: ANN001, ANN202
    """The reminder (its id, or itself when this file made it) that an event of another app's calendar is already: the
    same words at the same time, or for a series the same repeat standing on one of its times, however far either has
    been rolled. None for one not here."""
    if event.own_id:
        return None
    for _, _, _, ref in held.get((event.text, event.due_at), ()):
        return ref
    if event.recurring == "none":
        return None
    zone = ics_zones.series_zone(event.repeat_zone, zone)
    shared = recognise_rules.phase(event.recurring, event_times.wall(event.due_at, zone))
    for due, rule, day, ref in held.get((event.text, event.recurring, shared), ()):
        first, later = sorted((due, event.due_at))
        if next_due(rule, first, later - timedelta(seconds=1), zone, day or event.repeat_day, event_times.skipped(event.skips)) == later:
            return ref
    return None


def take_skips(session: Session, ref, event, zone) -> Reminder | None:  # noqa: ANN001
    """The days a newer file of the same series leaves out, added to the reminder it already is; one standing on such
    a day moves to the next. The reminder, or None when the file says nothing new."""
    reminder = ref if isinstance(ref, Reminder) else session.get(Reminder, ref)
    if reminder is None or event.recurring == "none" or (reminder.recurring, reminder.repeat_zone) != (event.recurring, event.repeat_zone):
        return None
    had = event_times.skipped(reminder.skip_dates)
    merged = {**had, **event_times.skipped(event.skips)}
    if merged == had:
        return None
    reminder.skip_dates = event_times.kept_skips(merged)
    zone = ics_zones.series_zone(reminder.repeat_zone, zone)
    due = event_times.wall(reminder.due_at, zone)
    if due.date() in merged:
        due = event_times.following(reminder.recurring, due, reminder.repeat_day or due.day, merged)
        move(reminder, event_times.stored(due, zone), zone)
    log_action(session, "edited", "reminder", reminder.id, "from a calendar file")
    return reminder


def next_due(rule: str, due: datetime, after: datetime, zone, repeat_day: int | None = None, skips=()) -> datetime | None:  # noqa: ANN001
    """The first time of a series starting at `due` that is past `after` (both naive UTC), walked in the series' days
    (`zone`); None when the rule has ended by then."""
    at = due.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)
    limit = after.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)
    anchor = repeat_day or at.day
    for _ in range(ROLL_STEPS):
        if at > limit:
            break
        at = event_times.following(rule, at, anchor, skips)
    return None if recognise_reminders.past_end(rule, at.date()) else clock.naive_utc(event_times.stored(at, zone))


def import_event(session: Session, event) -> tuple[str, Reminder]:  # noqa: ANN001
    """A calendar event as a reminder: the one this app wrote (its UID names
    it) is updated, so importing the same file twice doubles nothing. A new one
    is added unflushed: the caller flushes a whole file at once."""
    reminder = session.get(Reminder, event.own_id) if event.own_id else None
    verb = "updated"
    if reminder is None or reminder.deleted_at is not None:
        reminder, verb = Reminder(), "added"
        session.add(reminder)
    reminder.text = event.text
    reminder.due_at = event.due_at.replace(tzinfo=timezone.utc)
    reminder.priority = event.priority
    reminder.recurring = event.recurring
    reminder.repeat_zone = event.repeat_zone
    #: A series on the 31st standing on a shorter month's last day still means the 31st.
    reminder.repeat_day = event.repeat_day
    reminder.skip_dates = event.skips
    reminder.alert_minutes = event.alert_minutes
    reminder.done = event.done
    end = event.event_end
    #: A meeting's own, read back from this app's file, keeps its mark (`entry/meeting_reminder.py`).
    reminder.kind = "event" if end else "meeting" if reminder.kind == "meeting" else "reminder"
    reminder.end_at = end.replace(tzinfo=timezone.utc) if end else None
    #: Only what the file says; this app's own export writes the note's opening into DESCRIPTION, so an
    #: update leaves the stored description alone (it would double on every round trip).
    said = {"location": event.location, "people": event.people}
    if verb == "added":
        said["description"] = event.description
    for column, value in reminder_detail.stored(said).items():
        setattr(reminder, column, value)
    if verb == "updated":
        log_action(session, "edited", "reminder", reminder.id, "from a calendar file")
    return verb, reminder


def their_zone(tz_offset_minutes: int):  # noqa: ANN202
    """The person's own zone, which knows when their clocks change, when it is where they are now; else the offset
    alone. "Daily at 9" rolled on by an offset came an hour out across a daylight saving change."""
    zone = config.loaded_user_now().tzinfo
    offset = timedelta(minutes=tz_offset_minutes)
    if zone is not None and utcnow().replace(tzinfo=timezone.utc).astimezone(zone).utcoffset() == offset:
        return zone
    return timezone(offset)


#: What the log says of a time a task's words moved (`entry/task_follow.py`): the moment the new words were read.
_BY_WORDS = "moved with its words, read "


def moved_by_words(session: Session, reminder: Reminder, read_at: datetime) -> None:
    log_action(session, "edited", "reminder", reminder.id, f"{_BY_WORDS}{read_at.isoformat()}")


def words_read_at(session: Session, reminder: Reminder) -> datetime:
    """When the words that placed this reminder's time were read: the last rewording that moved it, else its making."""
    said = session.scalar(
        select(AuditLog.detail)
        .where(AuditLog.entity_type == "reminder", AuditLog.entity_id == reminder.id, AuditLog.detail.startswith(_BY_WORDS, autoescape=True))
        .order_by(AuditLog.id.desc())
        .limit(1)
    )
    return datetime.fromisoformat(said[len(_BY_WORDS):]) if said else clock.aware_utc(reminder.created_at)


def move(reminder: Reminder, to: datetime, zone=None) -> None:  # noqa: ANN001
    """A new start for a reminder; an event keeps its length (L-general-4724), so every way of moving one is right."""
    to = clock.naive_utc(to)
    if reminder.end_at is not None:
        zone = ics_zones.series_zone(reminder.repeat_zone, zone or config.loaded_user_now().tzinfo or timezone.utc)
        reminder.end_at = clock.aware_utc(event_times.moved_end(clock.naive_utc(reminder.due_at), clock.naive_utc(reminder.end_at), to, zone))
    #: With its zone, as every read of the row gives it: the answer to a move is read by the page as it is.
    reminder.due_at = clock.aware_utc(to)


def copy_series(session: Session, copy: Reminder, of: int) -> None:
    """A copy's repeat as that of the one it was made from: the days that one leaves out (a moved time left out plain,
    its own reminder standing for the first series), and the day of the month it means while the copy starts where it
    did."""
    source = session.get(Reminder, of)
    if source is None or copy.recurring == "none" or source.recurring != copy.recurring:
        return
    copy.skip_dates = event_times.kept_skips(dict.fromkeys(event_times.skipped(source.skip_dates), ""))
    if clock.naive_utc(copy.due_at) == clock.naive_utc(source.due_at):
        copy.repeat_day = source.repeat_day


def complete(session: Session, reminder: Reminder, tz_offset_minutes: int) -> None:
    """Done, or for a repeating reminder its next time: the rule is rolled on
    from the due time (`recognise.next_occurrence`) until it is ahead of now,
    in the person's days (`tz_offset_minutes`, minutes east of UTC), or in
    its own zone's (`repeat_zone`)."""
    if reminder.recurring and reminder.recurring != "none":
        was = reminder.due_at.replace(tzinfo=None).isoformat()
        zone = ics_zones.series_zone(reminder.repeat_zone, their_zone(tz_offset_minutes))
        due = reminder.due_at.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)
        now = utcnow().replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)
        # A 31st clamped to the 28th remembers it was a 31st (Brief 101b).
        anchor = reminder.repeat_day or due.day
        skips = event_times.skipped(reminder.skip_dates)
        for _ in range(ROLL_STEPS):
            due = event_times.following(reminder.recurring, due, anchor, skips)
            if due > now:
                break
        if recognise_reminders.past_end(reminder.recurring, due.date()):
            reminder.done = True  # that was its last time
            log_action(session, "edited", "reminder", reminder.id, "done")
            return
        reminder.repeat_day = anchor if anchor > 28 else None
        move(reminder, event_times.stored(due, zone), zone)
        reminder.done = False
        log_action(session, "edited", "reminder", reminder.id, "rolled on", payload={"ticked_from": was})
    else:
        reminder.done = True
        log_action(session, "edited", "reminder", reminder.id, "done")


def ticked(session: Session, limit: int = 5) -> list[tuple[Reminder, datetime]]:
    """Open repeats a tick rolled on, last ticked first, each with when (L-general-10052: they are never `done`,
    so Done said nothing of them). A tick whose time the reminder is back at was undone, and is left out."""
    log = session.execute(
        select(AuditLog.entity_id, AuditLog.created_at, AuditLog.payload)
        .where(AuditLog.entity_type == "reminder", AuditLog.action == "edited", AuditLog.payload.is_not(None))
        .order_by(AuditLog.id.desc())
        .limit(200)
    ).all()
    ids = {row.entity_id for row in log if (row.payload or {}).get("ticked_from")}
    if not ids:
        return []
    still = {r.id: r for r in session.scalars(select(Reminder).where(Reminder.id.in_(ids), Reminder.done.is_(False)))}
    out: dict[int, tuple[Reminder, datetime]] = {}
    for row in log:
        reminder, was = still.get(row.entity_id), (row.payload or {}).get("ticked_from")
        if reminder is None or not was or row.entity_id in out:
            continue
        if reminder.due_at.replace(tzinfo=None) > datetime.fromisoformat(was):
            out[row.entity_id] = (reminder, row.created_at)
    return list(out.values())[:limit]


def snooze(session: Session, reminder: Reminder, by: timedelta) -> None:
    """Later by `by`. A done reminder stays done: a notification left on screen after the tick
    must not open it again (INBOX 1747, row 5)."""
    if reminder.done:
        return
    move(reminder, utcnow() + by)
    reminder.done = False
    log_action(session, "edited", "reminder", reminder.id, "snoozed")


def move_to_bin(session: Session, reminder: Reminder) -> None:
    """To the recycle bin: hidden, not fired, restorable with its id."""
    log_action(session, "deleted", "reminder", reminder.id)
    reminder.deleted_at = utcnow()
    session.flush()


def restore(session: Session, reminder: Reminder) -> None:
    if reminder.deleted_at is not None:
        reminder.deleted_at = None
        log_action(session, "restored", "reminder", reminder.id)
        session.flush()


def purge(session: Session, reminder: Reminder) -> None:
    """For good; only a binned reminder (a live one goes to the bin first)."""
    if reminder.deleted_at is None:
        raise Conflict("Only a reminder in the bin can be deleted for good.")
    log_action(session, "purged", "reminder", reminder.id)
    session.delete(reminder)
    session.flush()


def done_on_notes(session: Session, entry_ids: list[int], since: datetime) -> list[Reminder]:
    """The reminders on these notes ticked off since then."""
    if not entry_ids:
        return []
    query = select(Reminder).where(Reminder.entry_id.in_(entry_ids), Reminder.done.is_(True), Reminder.done_at >= since, Reminder.deleted_at.is_(None))
    return list(session.scalars(query))


def set_already(session: Session, entry_ids: list[int], since: datetime) -> list[tuple[int | None, datetime, str]]:
    """(note, due, words) of every reminder on these notes, a done one too, and of any other due after `since`."""
    query = select(Reminder.entry_id, Reminder.due_at, Reminder.text).where(
        Reminder.deleted_at.is_(None), or_(Reminder.entry_id.in_(entry_ids), Reminder.due_at >= since)
    )
    return [(row[0], row[1], row[2]) for row in session.execute(query)]


def repeating(session: Session) -> set:
    """What already repeats: the words of every open repeating reminder, and (note, rule) of each made from a note."""
    rows = session.execute(select(Reminder.entry_id, Reminder.recurring, Reminder.text).where(
        Reminder.deleted_at.is_(None), Reminder.done.is_(False), Reminder.recurring.is_not(None), Reminder.recurring.not_in(("", "none"))
    )).all()
    return {row[2].casefold() for row in rows} | {(row[0], row[1]) for row in rows if row[0] is not None}


def open_on_notes(session: Session, entry_ids: list[int]) -> list[Reminder]:
    """The reminders on these notes still pending, soonest first."""
    if not entry_ids:
        return []
    return list(
        session.scalars(
            select(Reminder)
            .where(Reminder.entry_id.in_(entry_ids), Reminder.done.is_(False), Reminder.deleted_at.is_(None))
            .order_by(*ORDER)
        )
    )


def one_offs(session: Session, entry_ids: list[int], *, done: bool) -> list[Reminder]:
    """The reminders that fire once, on these notes or on none, that are done (or are not)."""
    return list(
        session.scalars(
            select(Reminder)
            .where(
                or_(Reminder.entry_id.in_(entry_ids), and_(Reminder.entry_id.is_(None), Reminder.document_id.is_(None))),
                Reminder.done.is_(done), Reminder.deleted_at.is_(None), or_(Reminder.recurring.is_(None), Reminder.recurring.in_(("", "none"))),
            )
            .order_by(*ORDER)
        )
    )


def set_done(session: Session, reminder: Reminder, done: bool) -> None:
    """A reminder that fires once marked done, or open again."""
    reminder.done = done
    log_action(session, "edited", "reminder", reminder.id, "done" if done else "reopened")


# --- with its note ----------------------------------------------------------


def on_note_with_binned(session: Session, entry_id: int) -> list[Reminder]:
    with session.no_autoflush, including_binned(session):
        return list(session.scalars(select(Reminder).where(Reminder.entry_id == entry_id)))


def gone_with(session: Session, entry: Entry) -> int:
    """How many reminders are in the bin because this note is: those that share its time there."""
    if entry.deleted_at is None:
        return 0
    return sum(row.deleted_at == entry.deleted_at for row in on_note_with_binned(session, entry.id))


def gone_by_note(session: Session, entry_ids: list[int]) -> dict[int, int]:
    """`gone_with` for many notes at once: {note id: how many are in the bin because it is}."""
    theirs = (
        select(Reminder.entry_id, func.count(Reminder.id)).join(Entry, Entry.id == Reminder.entry_id)
        .where(Reminder.entry_id.in_(entry_ids), Reminder.deleted_at == Entry.deleted_at).group_by(Reminder.entry_id)
    )
    with including_binned(session):
        return dict(session.execute(theirs).all())


def gone_with_bin(session: Session) -> int:
    """How many reminders are in the bin because their note is, over the whole bin."""
    theirs = select(func.count(Reminder.id)).join(Entry, Entry.id == Reminder.entry_id).where(Reminder.deleted_at == Entry.deleted_at)
    with including_binned(session):
        return session.scalar(theirs) or 0


def carry(session: Session, from_ids: list[int], to_id: int) -> dict[int, list[int]]:
    """A merge keeps one note: the folded notes' reminders are its own now, not binned with them. Which went from where,
    for the merge's Undo."""
    moved: dict[int, list[int]] = {}
    rows = select(Reminder.id, Reminder.entry_id).where(Reminder.entry_id.in_(from_ids), Reminder.deleted_at.is_(None))
    for reminder_id, entry_id in session.execute(rows):
        moved.setdefault(entry_id, []).append(reminder_id)
    session.execute(update(Reminder).where(Reminder.entry_id.in_(from_ids), Reminder.deleted_at.is_(None)).values(entry_id=to_id))
    return moved


def rehome(session: Session, moves: dict) -> None:
    """Each note's listed reminders onto it (a merge undone, or done again); a JSON undo row keys them by text."""
    for entry_id, ids in moves.items():
        session.execute(update(Reminder).where(Reminder.id.in_(ids)).values(entry_id=int(entry_id)))
