"""What the person did in a window, from every kind of thing (owner-1026b K20: "it should have looked for any notes,
documents or boards or maps I used or made or deleted, it should show my history, mention if I made or edited smth,
what objects or notes they were").

"What did I do last week", "what did I get up to yesterday", "what did I delete this week", "show my activity this
month": read from the rows, not a search. Notes, documents, boards, mind maps, reminders set and ticked off, and
what went to the bin, each said as made, edited, binned or done, grouped by day, newest first, each linked where it
can be opened. A window with nothing in it says so by name and gives the nearest days with something on either side.

A question that names a subject ("what did I write about sourdough last week") is left to the notes search; only the
doing verbs, the window and the kind words may be in it. Imported on first use (the composer's import budget).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tessellate.core import task_line
from tessellate.ai.realise import NUMBERS
from tessellate.core import clock
from tessellate.ai import question_noise, realise
from tessellate.ai.stat_answer import StatAnswer
from tessellate.ai import activity_goals, composer_plan
from tessellate.ai import when as when_words
from tessellate.ai.toolwords import _VERB, _VERBS
from tessellate.core.listing import listed
from tessellate.core.note_marks import NOTE_TARGET
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.ai.activity_recap import as_recap, length_wish
from tessellate.ai.thing_links import link as _link, thing_address, thing_link
from tessellate.core.calendar_words import MONTHS_LOWER, day_said, month_said

#: The person is asking about their own doings.
_OWN = re.compile(r"\b(?:i|i've|i'd|me|my|we|our)\b", re.I)
#: Said of the past: "what do I have on this week" asks what is coming, not
#: what was done, so a bare present "do" is not a recap.
_PAST = re.compile(r"\b(?:did|was|were|been)\b|\b\w+ed\b|\b(?:made|done|built|threw|thrown|got|activity|history)\b", re.I)
#: "what happened last week" has no "I" and asks the same: what the notebook saw happen (audit 1031 C27).
_HAPPENED = re.compile(r"^(?:so |ok |okay )?(?:what|whatever) (?:has |had )?(?:happened|went on|got done)\b", re.I)
#: "What happened in 1066" is history, not a day of the notebook's: no year before 1900 is one it saw.
_BEFORE_LIVING = re.compile(r"\b(?:in|of|during|around|since) (?:1[0-8]\d\d|[1-9]\d\d)\b(?! ?(?:words|notes|days))", re.I)
_DONE_BARE = re.compile(r"^(?:so\s+)?what (?:have|did) (?:i|we) (?:finish(?:ed)?|complete[d]?|get done|got done)(?: lately| recently| so far)?\s*\??$", re.I)
_LISTED = re.compile(r"\b(?:notes?|entries|entry)\b", re.I)
#: "stuff done today", "things I did yesterday", "what I got done this week": the
#: doing said of no thing in particular is "what did I do", with or without an "I"
#: (lane DT, the owner's screenshot). The noun is a frame word, so a subject
#: ("what did I write about work") still goes to the notes search.
GENERIC_DOING = re.compile(
    r"\b(?:(?:stuff|things?|work|everything|anything|bits)(?: (?:that|which))?|what)"
    r"(?: (?:i|we)(?:'ve| have| had)?)?(?: (?:have|has|was|were|been))?(?: (?:got|get|gotten))? (?:done|did|achieved|accomplished)\b",
    re.I,
)

#: Words that are neither a subject nor a doing: the question's frame.
_FRAME = frozenset(
    "what which show list tell give me my i i've i'd we our us all everything anything stuff things thing "
    "did do does done have has had been get got up to on in at over during the a an of for this that these is was were s "
    "please pls plz can could you u summary summarise summarize recap overview "
    "so far lately recently whole entire full other and or within both two weeks".split()
)
#: The kind words, mapped to the kinds they keep.
_KINDS = (
    ("note", re.compile(r"^notes?$")),
    ("document", re.compile(r"^(?:documents?|docs?)$")),
    ("board", re.compile(r"^(?:white)?boards?$")),
    ("map", re.compile(r"^(?:mind ?maps?|maps?|mindmaps?)$")),
    ("reminder", re.compile(r"^(?:reminders?|tasks?)$")),
    ("goal", re.compile(r"^goals?$")),
    ("step", re.compile(r"^steps?$")),
    ("image", re.compile(r"^(?:images?|pictures?|photos?|screenshots?)$")),
    ("file", re.compile(r"^(?:files?|attachments?|uploads?|pdfs?)$")),
    ("recording", re.compile(r"^(?:recordings?)$")),
)
#: "the notes and other things": every kind, the notes named first only as an example (L-chat-383).
_EVERY_KIND = re.compile(r"\b(?:other|all (?:the )?other|every other) (?:things?|kinds?|stuff|objects?)\b|\beverything\b|\band (?:the )?rest\b", re.I)
_KIND_WORD = {"note": "note", "document": "document", "board": "board", "map": "mind map", "reminder": "reminder",
              "goal": "goal", "step": "step", "image": "image", "file": "file", "recording": "recording"}
#: What "what did I finish" reads with no kind named: reminders, goals and their steps ticked off.
_DONE_KINDS = frozenset({"reminder", "goal", "step"})
_LIMIT = 30


@dataclass
class Asked:
    start: date
    end: date
    phrase: str
    verb: str
    kinds: frozenset[str]


def before_living(text: str) -> bool:
    """Whether the question names a year no one keeping this notebook has lived in."""
    return bool(_BEFORE_LIVING.search(text))


def _window(text: str, today: date) -> tuple[str, tuple] | None:
    """The first time phrase of the question and the span it names, if that span has begun."""
    found = when_words.find(text)
    if not found:
        return None
    phrase = found[0][2]
    span = when_words.span(phrase, today, "past")
    return (phrase, span) if span and span[0] <= today else None


def _kinds_named(rest: str) -> set[str] | None:
    """The kinds the leftover words name, or None when a word is neither a
    frame word nor a kind (a subject: not an own-activity question)."""
    kinds: set[str] = set()
    if _EVERY_KIND.search(rest):
        rest = _EVERY_KIND.sub(" ", rest)
        return set() if _kinds_named(rest) is not None else None
    for word in re.findall(r"[a-z']+", rest.lower()):
        if word in _FRAME:
            continue
        kind = next((k for k, pattern in _KINDS if pattern.match(word)), None)
        if not kind:
            return None
        kinds.add(kind)
    return kinds


def _kinds_asked(verb: str, kinds: set[str] | None) -> set[str] | None:
    """The kinds this reader answers for, or None when the question is another reader's."""
    if kinds is None:
        return None
    if verb == "done" and not kinds:
        return set(_DONE_KINDS)
    #: "notes I made or updated that week" is the window listing's: it lists the notes written and
    #: changed with the documents among them (windows 1206); the other kinds stay here (L-chat-383).
    if verb == "made_edited" and kinds == {"note"}:
        return None
    return kinds


def _is_dated_listing(text: str, back: object) -> bool:
    """"notes from 24 to 30 September" is a list by date, which leaves
    archived notes out; only "what is on" with no past verb reads as activity."""
    return bool(back and not _PAST.search(text) and _LISTED.search(text))


def _doing_of(text: str, phrase: str, back: object) -> str | None:
    """The most specific doing wins: "what did I delete" is binned, not "did".
    "Stuff done", "what I got done" is every doing (`GENERIC_DOING`)."""
    generic = GENERIC_DOING.search(text)
    if generic:
        return _doing_of(text[: generic.start()] + " " + text[generic.end() :], phrase, True)
    bare = text.replace(phrase, " ")
    #: "made or edited" asks for both, the two together (L-chat-383).
    said = {k for k, v in _VERBS if k in ("made", "edited") and re.search(rf"\b(?:{v})\b", bare, re.I)}
    if said == {"made", "edited"}:
        return "made_edited"
    verb = next((k for k, v in _VERBS if re.search(rf"\b(?:{v})\b", bare, re.I)), None)
    return "all" if verb is None and back else verb


def read(question: str, today: date) -> Asked | None:
    """The window, the doing and the kinds of an own-activity question, or a
    window-less catch-up ("what's been happening": the past week, every kind)."""
    if question_noise.catching_up(question):
        return Asked(today - timedelta(days=6), today, "last 7 days", "all", frozenset())
    #: "what have I finished" with no window reads what was ticked off lately, never a to-do that says "Finish" (L-chat-470).
    if _DONE_BARE.match((question or "").strip()):
        return Asked(today - timedelta(days=29), today, "last 30 days", "done", _DONE_KINDS)
    return _read_windowed(question, today)


def _gone_window(text: str, today: date, back):  # noqa: ANN001, ANN202
    """The window asked about, when it is of days gone by: "before you were born" and a day ahead are none."""
    if before_living(text) or not (back or _PAST.search(text)):
        return None
    return _window(text, today)


def _read_windowed(question: str, today: date) -> Asked | None:
    """The window, the doing and the kinds of an own-activity question, or
    None when it is not one (no window, no doing, or a subject named)."""
    text = length_wish(as_recap((question or "").strip()))[1]
    if not text or len(text) > 200:
        return None
    #: "What is on 14 August" with the day gone asks what that day held, in the
    #: present tense and with no "I": the plan's one date reader says so.
    back = composer_plan.lookback(text, today)
    generic = GENERIC_DOING.search(text)
    if not (back or _OWN.search(text) or _HAPPENED.match(text) or generic) or _is_dated_listing(text, back):
        return None
    window = _gone_window(text, today, back)
    if window is None:
        return None
    phrase, span = window
    verb = _doing_of(text, phrase, back)
    if verb is None:
        return None
    rest = text[: generic.start()] + " " + text[generic.end() :] if generic else text
    kinds = _kinds_asked(verb, _kinds_named(_VERB.sub(" ", re.sub(re.escape(phrase), " ", rest, flags=re.I))))
    if kinds is None:
        return None
    return Asked(span[0], min(span[1], today), phrase, verb, frozenset(kinds))


def _day_words(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if day == today - timedelta(days=1):
        return "Yesterday"
    label = f"{day:%a} {day.day} {day:%b}"
    return realise.localised_days(label if day.year == today.year else f"{label} {day.year}")


def _title_of(content: str) -> str:
    """A note's name in the feed: the one reader's (`composer_frame.note_title`), so the feed, the composer and the
    tools name a title-less note alike (D28), cut at 80 characters as before."""
    from tessellate.ai import composer_frame

    return realise.cut_title(composer_frame.note_title(content or "") or "Untitled", 80)


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return datetime.combine(start, time(0)), datetime.combine(end + timedelta(days=1), time(0))


def _local(at: datetime | None, zone) -> datetime | None:  # noqa: ANN001
    """A stored instant (UTC) on the person's clock, without its offset."""
    if at is None:
        return None
    at = clock.aware_utc(at)
    return at.astimezone(zone).replace(tzinfo=None)


def _entry_kind(entry) -> str:  # noqa: ANN001
    return {"board": "board", "map": "map"}.get(entry.board_kind or "", "note")


def _note_name(content: str) -> str:
    """A note's name as every surface says it (R9-15): its title, or its first words in quotes."""
    from tessellate.ai import composer_frame
    return composer_frame.feed_name(content)


_Event = tuple[datetime, str, str, str]


def _made_edited(out: list[_Event], kind: str, said: str, made: datetime | None, edited: datetime | None) -> None:
    """A made row, and an edited one when the edit is not the same day."""
    if made:
        out.append((made, "made", kind, said))
    if edited and (not made or edited.date() != made.date()):
        out.append((edited, "edited", kind, said))


def _entry_events(session: Session, lo: datetime, hi: datetime, inside) -> list[_Event]:  # noqa: ANN001
    from tessellate.core.database import Entry

    out: list[_Event] = []
    entries = session.scalars(
        select(Entry).where(
            Entry.is_private == False,  # noqa: E712
            Entry.map_topic == False,  # noqa: E712
            Entry.is_draft == False,  # noqa: E712
            ((Entry.created_at >= lo) & (Entry.created_at < hi))
            | ((Entry.edited_at >= lo) & (Entry.edited_at < hi))
            | ((Entry.deleted_at >= lo) & (Entry.deleted_at < hi)),
        )
    ).all()
    for entry in entries:
        kind = _entry_kind(entry)
        title = _note_name(entry.content) if kind == "note" else _title_of(entry.content)
        said = f"**{title}** (now in the bin)" if entry.is_deleted else _link(kind, entry.id, title)
        _made_edited(out, kind, said, inside(entry.created_at), inside(entry.edited_at))
        binned = inside(entry.deleted_at)
        if entry.is_deleted and binned:
            out.append((binned, "binned", kind, f"**{title}**"))
    return out


def _document_events(session: Session, lo: datetime, hi: datetime, inside) -> list[_Event]:  # noqa: ANN001
    from tessellate.core.database import Document

    out: list[_Event] = []
    documents = session.scalars(
        select(Document).where(
            Document.is_private.is_(False),
            ((Document.created_at >= lo) & (Document.created_at < hi))
            | ((Document.updated_at >= lo) & (Document.updated_at < hi))
            | ((Document.deleted_at >= lo) & (Document.deleted_at < hi))
        )
    ).all()
    for doc in documents:
        title = realise.cut_title((doc.title or "Untitled").strip(), 80)
        said = f"**{title}** (now in the bin)" if doc.deleted_at is not None else _link("document", doc.id, title)
        _made_edited(out, "document", said, inside(doc.created_at), inside(doc.updated_at))
        binned = inside(doc.deleted_at)
        if binned:
            out.append((binned, "binned", "document", f"**{title}**"))
    return out


def _board_edit_events(session: Session, lo: datetime, hi: datetime, inside) -> list[_Event]:  # noqa: ANN001
    """A board or mind map edited: a card, shape or sketch put on it, once a day, never on the day it was made
    (L-chat-383: a board's cards were the one edit the recap could not see)."""
    from tessellate.core.database import Entry
    from tessellate.core.database_models_more import WhiteboardNode, WhiteboardObject, WhiteboardSketch

    days: dict[tuple[int, date], datetime] = {}
    for model in (WhiteboardNode, WhiteboardObject, WhiteboardSketch):
        for board_id, at in session.execute(select(model.board_id, model.created_at).where(model.board_id.is_not(None), model.created_at >= lo, model.created_at < hi)).all():
            at = inside(at)
            if at is not None:
                key = (board_id, at.date())
                days[key] = max(days.get(key, at), at)
    if not days:
        return []
    boards = {e.id: e for e in session.scalars(select(Entry).where(Entry.id.in_({b for b, _ in days}), Entry.is_board == True,  # noqa: E712
                                                                    Entry.is_deleted == False, Entry.is_private == False)).all()}  # noqa: E712
    out: list[_Event] = []
    for (board_id, day), at in days.items():
        board = boards.get(board_id)
        made = inside(board.created_at) if board is not None else None
        if board is None or (made is not None and made.date() == day):
            continue
        kind = _entry_kind(board)
        out.append((at, "edited", kind, _link(kind, board.id, _title_of(board.content))))
    return out


def _upload_events(session: Session, lo: datetime, hi: datetime, inside) -> list[_Event]:  # noqa: ANN001
    """Images, files and recordings added in the window (L-chat-383)."""
    from tessellate.core.database import Attachment, Entry
    from tessellate.core.database_models_more import MediaUpload, Recording

    media = session.scalars(select(MediaUpload).where(MediaUpload.created_at >= lo, MediaUpload.created_at < hi)).all()
    rows = session.execute(select(Attachment).join(Entry, Entry.id == Attachment.entry_id)
                           .where(Attachment.created_at >= lo, Attachment.created_at < hi, Entry.is_private == False)).scalars().all()  # noqa: E712
    recs = session.scalars(select(Recording).where(Recording.created_at >= lo, Recording.created_at < hi, Recording.deleted_at.is_(None))).all()
    made = [(m.created_at, "image", m.original_name or m.filename) for m in media if not getattr(m, "board_only", False)]
    made += [(a.created_at, "image" if (a.mime or "").startswith("image/") else "file", a.filename) for a in rows]
    made += [(r.created_at, "recording", (r.title or "Untitled recording").strip()) for r in recs]
    return [(at, "made", kind, f"**{title}**") for when, kind, title in made if (at := inside(when)) is not None]


def _reminder_events(session: Session, lo: datetime, hi: datetime, inside) -> list[_Event]:  # noqa: ANN001
    from tessellate.ai.reminder_private import reminder_texts
    from tessellate.core.database import Reminder
    from tessellate.repo import reminders as reminder_repo

    out: list[_Event] = []
    reminders = session.scalars(
        select(Reminder).where(
            ((Reminder.done_at >= lo) & (Reminder.done_at < hi)) | ((Reminder.created_at >= lo) & (Reminder.created_at < hi))
        )
    ).all()
    #: The answer is a statistic, so with a model up it goes to the model as
    #: facts: a reminder made from a private note says none of its words.
    texts = reminder_texts(session, reminders)
    for reminder in reminders:
        text = realise.cut_title(texts[reminder.id].strip(), 80)
        done, made = inside(reminder.done_at), inside(reminder.created_at)
        if reminder.done and done:
            out.append((done, "done", "reminder", text))
        if made and reminder.deleted_at is None:
            out.append((made, "made", "reminder", text))
    #: A repeat ticked is open again, so it is never `done` (L-general-10808): its tick is in the log.
    rolled = [(r, when) for r, at in reminder_repo.ticked(session, 200) if (when := inside(at))]
    texts = reminder_texts(session, [r for r, _ in rolled])
    out += [(when, "done", "reminder", realise.cut_title(texts[r.id].strip(), 80)) for r, when in rolled]
    return out


def _events(session: Session, start: date, end: date, zone) -> list[_Event]:  # noqa: ANN001
    """(when, doing, kind, said) for every change inside the window, on the
    person's clock. The rows are fetched a day wider each side (stored in
    UTC) and cut to the window after the clock change."""
    win_lo, win_hi = _bounds(start, end)
    lo, hi = win_lo - timedelta(days=1), win_hi + timedelta(days=1)

    def inside(at: datetime | None) -> datetime | None:
        at = _local(at, zone)
        return at if at is not None and win_lo <= at < win_hi else None

    out = [
        *_entry_events(session, lo, hi, inside),
        *_board_edit_events(session, lo, hi, inside),
        *_document_events(session, lo, hi, inside),
        *_reminder_events(session, lo, hi, inside),
        *activity_goals.events(session, lo, hi, inside),
        *_upload_events(session, lo, hi, inside),
    ]
    out.sort(key=lambda row: row[0], reverse=True)
    return out


def _nearest(session: Session, start: date, end: date, zone) -> tuple[date | None, date | None]:  # noqa: ANN001
    """The latest day with something made before the window, the earliest
    after (on the stored clock; a day either way at the edge is fine here)."""
    from tessellate.core.database import Document, Entry

    lo, hi = _bounds(start, end)
    visible = (Entry.is_private == False, Entry.map_topic == False, Entry.is_draft == False)  # noqa: E712
    before = [
        session.scalar(select(func.max(Entry.created_at)).where(Entry.created_at < lo, *visible)),
        session.scalar(select(func.max(Document.created_at)).where(Document.created_at < lo)),
    ]
    after = [
        session.scalar(select(func.min(Entry.created_at)).where(Entry.created_at >= hi, *visible)),
        session.scalar(select(func.min(Document.created_at)).where(Document.created_at >= hi)),
    ]
    b = max((_local(d, zone) for d in before if d), default=None)
    a = min((_local(d, zone) for d in after if d), default=None)
    return (b.date() if b else None), (a.date() if a else None)


def _span(start: date, end: date, today: date) -> str:
    """"12 to 18 October", "28 September to 4 October"."""
    if start.month == end.month and start.year == end.year:
        #: Put in the reader's own order whole: `day_said` has turned its own day round already, which gave "(18 to December 25)".
        return realise.localised_days(f"{start.day} to {end.day} {month_said(end, today)}")
    return f"{_say_day(start, today)} to {_say_day(end, today)}"


def _say_day(day: date, today: date) -> str:
    return realise.localised_days(day_said(day, today))


_DOING_WORDS = {"made": "made", "edited": "edited", "binned": "binned", "done": "ticked off"}
_ARTICLE = {"note": "the note", "document": "the document", "board": "the board", "map": "the mind map", "reminder": "the reminder",
            "goal": "the goal", "step": "the step", "image": "the image", "file": "the file", "recording": "the recording"}
#: An upload is added, not made.
_ADDED = {"image": "added", "file": "uploaded", "recording": "recorded"}


def _n(count: int) -> str:
    return NUMBERS[count] if count < len(NUMBERS) else str(count)


def _clause(doing: str, kind: str, said: str) -> str:
    if kind in ("reminder", "goal") and doing == "made":
        return f"set {_ARTICLE[kind]} {said}"
    if kind == "goal" and doing == "done":
        return f"reached {_ARTICLE[kind]} {said}"
    if doing == "made" and kind in _ADDED:
        return f"{_ADDED[kind]} {_ARTICLE[kind]} {said}"
    return f"{_DOING_WORDS[doing]} {_ARTICLE[kind]} {said}"


def _window_said(asked: Asked) -> str:
    from tessellate.ai import composer

    return composer.window_said(asked.phrase, (asked.start, asked.end))


def _empty(asked: Asked, session: Session, today: date, zone) -> str:  # noqa: ANN001
    when = _window_said(asked)
    what = {"made": "made", "edited": "edited", "binned": "binned", "done": "ticked off", "made_edited": "made or edited"}.get(asked.verb, "made, edited, ticked off or binned")
    #: "what did I finish" reads every kind that is ticked off, said as one "Nothing".
    named = asked.kinds - _DONE_KINDS if asked.kinds == _DONE_KINDS else asked.kinds
    things = " or ".join(sorted(_KIND_WORD[k] + "s" for k in named))
    lead = f"No {things} were {what} {when}." if named else f"Nothing was {what} {when}."
    before, after = _nearest(session, asked.start, asked.end, zone)
    if before and after:
        return f"{lead} The nearest days with something new are {_say_day(before, today)} before it and {_say_day(after, today)} after it."
    if before:
        return f"{lead} The last thing before it was made on {_say_day(before, today)}."
    if after:
        return f"{lead} The first thing after it was made on {_say_day(after, today)}."
    #: An empty notebook says one thing on every surface (composer_empty.EMPTY_NOTEBOOK).
    from tessellate.ai import composer_empty

    return composer_empty.EMPTY_NOTEBOOK if not asked.kinds else lead


def besides_notes(session: Session, window: tuple[date, date], when: str, zone) -> str:  # noqa: ANN001
    """What else was made or edited in a window with no note, named, or "" (the owner, 2026-12-13:
    "nothing went into your notes" and "you made one document" said together); days as the recap reads them."""
    rows = [r for r in _events(session, window[0], window[1], zone) if r[2] != "note" and r[1] in ("made", "edited")]
    if not rows:
        return ""
    named = list(dict.fromkeys(said for _, _, _, said in rows))
    shown = ", ".join(named[:3]) + (f" and {len(named) - 3} more" if len(named) > 3 else "")
    return f"But you {_summary(rows)} {when}: {shown}."


def _summary(rows: list[tuple[datetime, str, str, str]]) -> str:
    counts: dict[str, int] = {}
    kinds: dict[str, set[str]] = {}
    things: dict[str, set[tuple[str, str]]] = {}
    for _, doing, kind, said in rows:
        counts[doing] = counts.get(doing, 0) + 1
        kinds.setdefault(doing, set()).add(kind)
        things.setdefault(doing, set()).add((kind, said))
    parts = []
    for doing, word in (("made", "made"), ("edited", "edited"), ("binned", "binned"), ("done", "ticked off")):
        if counts.get(doing):
            n = counts[doing]
            #: "made seven notes" when they are all one kind, else "things".
            one = next(iter(kinds[doing])) if len(kinds[doing]) == 1 else ""
            #: One board edited on two days is "edited one board twice", not "two boards".
            distinct = len(things[doing])
            noun = (_KIND_WORD[one] if one else "thing") + ("" if distinct == 1 else "s")
            times = "" if distinct == n else " twice" if n == 2 else f" {_n(n)} times"
            #: Pictures and files are added, not made.
            said = "added" if doing == "made" and kinds[doing] <= set(_ADDED) else word
            parts.append(f"{said} {_n(distinct)} {noun}{times}")
    if len(parts) > 1:
        return listed(parts)
    return parts[0] if parts else ""


def _by_day(rows: list[_Event], glosses: dict[str, str] | None = None) -> dict[date, list[str]]:
    """Each day's clauses. A made note with a gloss is said as what it holds,
    its sentence ending off so clauses join (audit 1031 C27: "what did I do
    last weekend" is not a creation log)."""
    by_day: dict[date, list[str]] = {}
    for when_at, doing, kind, said in rows[:_LIMIT]:
        gloss = glosses.get(said) if glosses and doing == "made" and kind == "note" else None
        #: Beside "made the reminder", a note's words need their verb too; a day of notes alone needs none.
        if gloss and any(r[2] != "note" or r[1] != "made" for r in rows[:_LIMIT] if r[0].date() == when_at.date()):
            gloss = f"wrote {gloss}"
        by_day.setdefault(when_at.date(), []).append(gloss.rstrip(".!? ") if gloss else _clause(doing, kind, said))
    return by_day


#: Clauses said on one day's line: a day of twelve edits was one 1,200
#: character bullet (audit 1029 C11); the rest are counted, never dropped silently.
_PER_DAY = 5


def _stop(said: str) -> str:
    """No second stop after a line whose link text or cut already ends one ("day.](#/notes/12)." L-chat-624)."""
    return "" if re.search(r"[.!?…](?:\]\(#/notes/\d+\))?$", said) else "."


def _day_lines(by_day: dict[date, list[str]], today: date) -> list[str]:
    lines = []
    for day, clauses in by_day.items():
        said = "; ".join(clauses[:_PER_DAY]) + (f"; and {_n(len(clauses) - _PER_DAY)} more" if len(clauses) > _PER_DAY else "")
        lines.append(f"- **{_day_words(day, today)}:** {said}{_stop(said)}")
    return lines


def _filtered(rows: list[_Event], asked: Asked) -> list[_Event]:
    if asked.verb in _DOING_WORDS:
        rows = [r for r in rows if r[1] == asked.verb]
    elif asked.verb == "made_edited":
        rows = [r for r in rows if r[1] in ("made", "edited")]
    return [r for r in rows if r[2] in asked.kinds] if asked.kinds else rows


def _head(asked: Asked, today: date) -> str:
    when = _window_said(asked)
    #: "In October (1 to 31 October)" says the month twice: a window that names its month needs no span.
    named = any(m in (asked.phrase or "").lower() for m in MONTHS_LOWER)
    return f"{when[:1].upper()}{when[1:]}" + (f" ({_span(asked.start, asked.end, today)})" if asked.start != asked.end and not named else "")


_HEADING = re.compile(r"^\s*#{1,6}\s")
_MARKS = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def _first_sentence(text: str) -> str:
    #: A note of several lines is one sentence a line, never "Phone 020 7946 0011 Dentist check-up" run together (L189).
    #: A heading is not said and a bullet loses its mark: "## Actions" and "- Lena" leaked as markdown (L-chat-624).
    lines = [" ".join(_MARKS.sub("", line).split()) for line in text.splitlines() if line.strip() and not _HEADING.match(line)] or [text.lstrip("# ")]
    if len(lines) > 1:
        return realise.cut_title(". ".join(line.rstrip(".") if i + 1 == len(lines) else line.rstrip(".!?") for i, line in enumerate(lines)), 140)
    return realise.cut_title(re.split(SENTENCE_END + r"\s", " ".join(text.split()), maxsplit=1)[0], 140)


_CHECK_ITEM = re.compile(task_line.named())


def _checklist_gist(body: str) -> str:
    """A checklist said in words, not as its markdown (R9-16): its unticked items by name,
    or "all four done"; "" when the body is not made of checklist lines."""
    lines = [ln for ln in body.splitlines() if ln.strip()]
    found = [_CHECK_ITEM.match(ln) for ln in lines]
    if not lines or not all(found):
        return ""
    open_ = [m.group(2) for m in found if m.group(1) == " "]
    if not open_:
        return f"all {_n(len(found))} done"
    return f"{realise.join_items(open_)} still open"


def _glosses(session: Session, rows: list[_Event]) -> dict[str, str]:
    """A made note's line on "what did I do on 25 October": what it says, not that it was made (audit
    1030 Z28). A titled note is its link and first sentence; an untitled one its sentence as the link."""
    from tessellate.ai import composer_read
    from tessellate.core.database import Entry

    found = {r[3]: int(m.group(1)) for r in rows if r[1] == "made" and r[2] == "note" and (m := NOTE_TARGET.search(r[3]))}
    contents = dict(session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(set(found.values())))).all()) if found else {}
    said: dict[str, str] = {}
    for key, ident in found.items():
        content = str(contents.get(ident) or "")
        name, start = composer_read._title(content)  # noqa: SLF001
        body = (_checklist_gist(content[start:]) or _first_sentence(re.sub(r"^[*>\s]+", "", content[start:].strip()))) if start else ""
        if start:
            said[key] = f"{key}: {body}" if body else key
        elif name:
            said[key] = f"[{realise.cut_title(content, 140)}](#/notes/{ident})"
    return said


def _recap_lines(rows: list[_Event], asked: Asked, today: date, glosses: dict[str, str] | None = None) -> list[str]:
    by_day = _by_day(rows, glosses if asked.start != asked.end else None)
    if asked.start == asked.end:
        #: One day: the head already says which, so no day label per line.
        said = [f"- {clause[:1].upper()}{clause[1:]}." for clause in by_day.get(asked.start, [])]
        if glosses:
            said = [f"- {glosses[r[3]]}" if r[1] == "made" and r[3] in glosses else line for r, line in zip(rows[:_LIMIT], said)]
        return said
    return _day_lines(by_day, today)


def _named_on(session: Session, day: date) -> list[str]:
    """Lines of the notes whose own text names `day` ("Ran 6 km on 25 October."): what happened that day is
    what the notes say happened, before the log of when notes were made (W8 B15)."""
    from tessellate.ai import composer_ahead, composer_read
    from tessellate.core.database import LIKE_ESCAPE, Entry

    month = MONTHS_LOWER[day.month - 1]
    like = [f"%{day.day} {month}%", f"%{day.day:02d} {month}%", f"%{month} {day.day}%", f"%{day.isoformat()}%"]
    entries = session.scalars(
        select(Entry).where(
            Entry.is_private == False, Entry.map_topic == False, Entry.is_draft == False, Entry.is_deleted == False,  # noqa: E712
            or_(*(func.lower(Entry.content).like(pattern, escape=LIKE_ESCAPE) for pattern in like)),
        )
    ).all()
    out: list[str] = []
    for entry in entries[:8]:
        title = _note_name(entry.content)
        _, start = composer_read._title(entry.content or "")  # noqa: SLF001
        for sentence in re.split(SENTENCE_END + r"\s+|\n+", (entry.content or "")[start or 0:]):
            said = " ".join(sentence.split()).lstrip("#*>-[] ")
            if said and composer_ahead.date_in(said, date(day.year, 1, 1)) == day:
                out.append(f"- {said} {_link('note', entry.id, title)}")
                break
    return out


# --- a period by theme (L-chat-337, composer audit 1206 #21) ----------------------
#
# "Summarise this month" was a dated log, a line a day; a month is read by what it
# was about: the notes that share a word in their titles or first lines are one
# theme ("Garden: Garden plan, Garden pests"), named by that word, largest first,
# and the notes no theme holds come last. Pure text over the notes made in the window.

#: A window of more than a week is read by theme; a week or less stays a log by day.
_THEME_MIN_DAYS = 8
#: Fewer made notes than this are a short log already.
_THEME_MIN_NOTES = 4
#: Themes said, and notes named on the "Also" line, before the rest are counted.
_THEME_MOST = 5
_THEME_ALSO = 6
_THEME_HEAD = 60


def _theme_stems(text: str) -> dict[str, str]:
    """Each stem of a text's words with the first way the text writes it; never a number."""
    from tessellate.ai.composer_ask import _words

    out: dict[str, str] = {}
    for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text):
        got = _words(word)
        if got and got[0] not in out:
            out[got[0]] = word
    return out


def _theme_read(content: str) -> tuple[dict[str, str], dict[str, str]]:
    """A note's title stems and the stems of its title and first words."""
    from tessellate.ai import composer_read

    content = str(content or "")
    _name, start = composer_read._title(content)  # noqa: SLF001
    title = content[:start] if start else ""
    head = " ".join(content[start or 0:].split()[:_THEME_HEAD])
    return _theme_stems(title), {**_theme_stems(head), **_theme_stems(title)}


def _theme_best(notes: list[tuple[str, dict[str, str], dict[str, str]]], left: list[int]) -> tuple[str, list[int]] | None:
    """The stem most of the `left` notes share (a title stem counts twice, and one title must hold it), with its notes."""
    score: Counter[str] = Counter()
    holders: dict[str, list[int]] = {}
    for i in left:
        for stem in notes[i][2]:
            score[stem] += 2 if stem in notes[i][1] else 1
            holders.setdefault(stem, []).append(i)
    ranked = [s for s in score if len(holders[s]) > 1 and any(s in notes[i][1] for i in holders[s])]
    if not ranked:
        return None
    stem = min(ranked, key=lambda s: (-score[s], -len(holders[s]), s))
    return stem, holders[stem]


def _theme_group(notes: list[tuple[str, dict[str, str], dict[str, str]]]) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """Greedy themes: the best shared stem, its notes taken out, then the next; what no two notes share is left loose."""
    left = list(range(len(notes)))
    found: list[tuple[str, list[str]]] = []
    while len(found) < _THEME_MOST and (best := _theme_best(notes, left)):
        stem, held = best
        word = next(notes[i][1][stem] for i in held if stem in notes[i][1])
        found.append((word[:1].upper() + word[1:].lower(), [notes[i][0] for i in held]))
        left = [i for i in left if i not in held]
    return found, [notes[i][0] for i in left]


def _theme_names(links: list[str], cap: int) -> str:
    shown = links[:cap]
    more = len(links) - len(shown)
    if more:
        return ", ".join(shown) + f" and {_n(more)} more"
    return listed(shown)


def _theme_lines(session: Session, rows: list[tuple]) -> list[str] | None:
    """The made notes of `rows` as theme lines, or None when they are too few or no two share a theme."""
    from tessellate.core.database import Entry

    made = [(r[3], int(m.group(1))) for r in rows if r[1] == "made" and r[2] == "note" and (m := NOTE_TARGET.search(r[3]))]
    if len(made) < _THEME_MIN_NOTES:
        return None
    contents = dict(session.execute(select(Entry.id, Entry.content).where(Entry.id.in_({i for _l, i in made}))).all())
    found, loose = _theme_group([(link, *_theme_read(contents.get(ident) or "")) for link, ident in made])
    if not found:
        return None
    said = [f"- **{word}** ({_n(len(links))} notes): {_theme_names(links, _THEME_ALSO)}." for word, links in found]
    if loose:
        said.append(f"- **Also:** {_theme_names(loose, _THEME_ALSO)}.")
    return said


def _themed(session: Session, rows: list[_Event], asked: Asked) -> list[str] | None:
    """A "what did I do" over a week said by theme, then what else changed, reminders set as a count (L-chat-337, 485)."""
    if asked.verb != "all" or (asked.end - asked.start).days + 1 < _THEME_MIN_DAYS:
        return None
    themed = _theme_lines(session, rows)
    other = [_clause(r[1], r[2], r[3]) for r in rows if r[2] != "reminder" and not (r[1] == "made" and r[2] == "note")] + [f"set {_n(n)} reminder{'s' * (n > 1)}" for n in [sum(r[1:3] == ("made", "reminder") for r in rows)] if n]
    if themed and other:
        themed.append("- **Also changed:** " + "; ".join(other[:_PER_DAY]) + (f"; and {_n(len(other) - _PER_DAY)} more" if len(other) > _PER_DAY else "") + ".")
    return themed


def _news(rows: list) -> list:
    """The rows whose words may be said: a reminder on a private note is counted and is not news."""
    from tessellate.ai.reminder_private import PRIVATE_REMINDER

    return [r for r in rows if r[3] != PRIVATE_REMINDER]


def answer(question: str, session: Session, now: datetime) -> StatAnswer | None:
    """The activity recap, or None when `question` is not an own-activity question with a window."""
    from tessellate.ai import question_noise

    asked_text = question_noise.repair(question_noise.tidy(question or ""))
    today, zone = now.date(), now.tzinfo or timezone.utc
    asked = read(asked_text, today)
    if asked is None:
        return None
    rows = _filtered(_events(session, asked.start, asked.end, zone), asked)
    named = _named_on(session, asked.start) if asked.start == asked.end and asked.verb == "all" else []
    if named and not rows:
        return StatAnswer(kind="activity", text="\n".join([f"{_head(asked, today)}, your notes say:", *named]), facts=[])
    if not rows:
        return StatAnswer(kind="activity", text=_empty(asked, session, today, zone), facts=[])
    #: Only a "what did I do" (every kind of change) is said as what the notes hold.
    glosses = _glosses(session, rows) if asked.verb == "all" else None
    themed = _themed(session, rows, asked)
    from tessellate.ai import composer_extra  # the composer's front door (tests/test_composer_boundary.py)

    lines = [*composer_extra.composer_happened.recap_lead(session, _news(rows), _window_said(asked), bool(themed)), f"{_head(asked, today)} you {_summary(rows)}:", *(themed or _recap_lines(rows, asked, today, glosses))]
    if named:
        lines = [f"{_head(asked, today)}, your notes say:", *named, "", *lines]
    if len(rows) > _LIMIT and not themed:
        lines.append(f"And {len(rows) - _LIMIT} more.")
    facts = [{"when": r[0].isoformat(), "doing": r[1], "kind": r[2], "what": r[3]} for r in rows[:_LIMIT]]
    return StatAnswer(kind="activity", text="\n".join(lines), facts=facts)


_BOARD_NOUNS = {"board": "(?:white)?boards?|canvas(?:es)?", "map": "mind ?maps?|mindmaps?|maps?"}
_BOARD_SHOWN = 12


def boards(question: str, session: Session, now: datetime) -> StatAnswer | None:
    """"show me my boards", "what maps do I have": the boards or mind maps
    themselves, linked, last changed first (INBOX 1357, class F: both were
    answered from the notes' text). None for any other question."""
    from tessellate.ai import act_registry, question_noise
    from tessellate.core.database import Entry

    text = question_noise.repair(question_noise.tidy(question or "")).lower()
    kind = next((k for k, nouns in _BOARD_NOUNS.items() if re.match(act_registry._listing(nouns), text)), None)
    if kind is None:
        return None
    today, zone = now.date(), now.tzinfo or timezone.utc
    rows = [
        e for e in session.scalars(
            select(Entry).where(Entry.is_board == True, Entry.is_deleted == False, Entry.is_private == False)  # noqa: E712
            .order_by(Entry.updated_at.desc())
        ).all()
        if _entry_kind(e) == kind
    ]
    word = _KIND_WORD[kind]
    if not rows:
        return StatAnswer(kind="boards", text=f"You have no {word}s yet.", facts=[])
    lead = f"You have one {word}:" if len(rows) == 1 else f"You have {_n(len(rows))} {word}s, last changed first:"
    lines = [lead]
    for e in rows[:_BOARD_SHOWN]:
        changed = _local(e.updated_at or e.created_at, zone)
        lines.append(f"- {_link(kind, e.id, _title_of(e.content))} (changed {_say_day(changed.date(), today)})")
    if len(rows) > _BOARD_SHOWN:
        lines.append(f"And {_n(len(rows) - _BOARD_SHOWN)} more in the Library.")
    facts = [{"kind": kind, "id": e.id, "title": _title_of(e.content)} for e in rows[:_BOARD_SHOWN]]
    return StatAnswer(kind="boards", text="\n".join(lines), facts=facts)


#: Names other modules read through this one (a re-export is not an unused import).
__all__ = ["as_recap", "thing_address", "thing_link"]
