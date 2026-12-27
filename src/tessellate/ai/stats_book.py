"""The things the Statistics page counts, as the things themselves (owner, 2026-12-22).

Every figure on the page, every bar and every answer of its ask box is the length (or the summed words, bytes or
minutes) of one list of `Item`s from here, and what a figure opens is that same list: the number opened is the number
shown because it is the same rows, not a second query that ought to agree.

What counts as a note is what Chat counts ("how many notes do I have"): live, not in the bin or the archive, not a
board, not a draft and never private. A private note is in no list here, and neither is anything read from one: its
links, its files, its reminders, its promises.
"""

from __future__ import annotations

import re
import threading
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, tzinfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tessellate.ai import notebook_tasks
from tessellate.ai.notebook_filters import _tags_of
from tessellate.ai.query_kinds import note_words
from tessellate.ai.stats_period import Period
from tessellate.core import first_line
from tessellate.core import filetypes, text_memo
from tessellate.core.database import (
    Attachment, Category, Conversation, Entity, EntityMention, Entry, EntryLink, EntryOpen, EntryRevision, Goal, GoalItem,
    Reminder, UNCATEGORISED, writes,
)
from tessellate.core.database_models_review import ReviewCard
from tessellate.core.database_models_more import Document, MediaUpload, Recording
from tessellate.core.read_scope import scope
from tessellate.entry import filing_check, manager
from tessellate.repo import goals as goals_repo
from tessellate.repo import review
from tessellate.repo import study as study_repo


@dataclass(frozen=True, slots=True)
class Item:
    """One counted thing. `kind` and `id` are what a press opens; `note` is the note it was read from, whose category,
    tags and names it shares; `weight` is its words, bytes or milliseconds where those are what is counted."""

    kind: str
    id: int | str
    at: datetime | None = None
    note: int = 0
    weight: int = 1
    title: str = ""
    due: datetime | None = None


@dataclass(frozen=True, slots=True)
class NoteFacts:
    category: str
    tags: tuple[str, ...]
    names: tuple[str, ...] = ()
    title: str = ""

    def filed_as(self, word: str) -> bool:
        """Whether the note is titled, tagged or filed under every word of `word` (a mention is not filing)."""
        held = {w.removesuffix("s") for w in re.findall(r"\w+", f"{self.title} {' '.join(self.tags)} {self.category}".lower())}
        return all(w.removesuffix("s") in held for w in word.lower().split())


@dataclass(frozen=True)
class Narrow:
    """What a count is kept to: a category, a tag, a person or place, a word the note says, days of the week (0 is
    Monday) and hours of the day."""

    category: str = ""
    tag: str = ""
    name: str = ""
    word: str = ""
    weekdays: tuple[int, ...] = ()
    hours: tuple[int, ...] = ()
    filed: str = ""

    @property
    def of_note(self) -> bool:
        return bool(self.category or self.tag or self.name or self.word or self.filed)

    @property
    def of_time(self) -> bool:
        return bool(self.weekdays or self.hours)


class Book:
    """The notebook as lists of items, read once and kept while nothing in it is written (`book`)."""

    def __init__(self, session: Session, now: datetime):
        self.now = now
        self.zone: tzinfo = now.tzinfo
        self.names: dict[str, str] = {}  # a person's or place's name: "person" or "place"
        self.titles: dict[int, str] = {}  # the names of the notes a list has shown (`stats_say.titles`)
        self.archived = 0
        self._lists: dict[str, list[Item]] = {}
        self._days: dict[str, list[date | None]] = {}
        self._words: dict[str, tuple[frozenset[int], str, bool]] = {}
        self.facts: dict[int, NoteFacts] = {}
        self.drawn_in: set[int] = set()  # the notes with a picture in their text
        self._notes(session)
        for load in (_links, _names, _revisions, _reminders, _goals, _documents, _tasks, _boards, _files, _chats, _opened, _cards):
            load(self, session)

    def _notes(self, session: Session) -> None:
        categories = dict(session.execute(select(Category.id, Category.name)).all())
        base = manager.note_filter(select(Entry.id, Entry.content, Entry.tags, Entry.category_id, Entry.created_at, Entry.archived_at))
        notes, open_boxes, ticked = [], [], []
        for ident, content, raw, category, made, archived in session.execute(base.where(Entry.is_private.is_(False)).order_by(Entry.created_at, Entry.id)):
            if archived is not None:
                self.archived += 1
                continue
            at = self.local(made)
            self.facts[ident] = NoteFacts(categories.get(category, UNCATEGORISED), tuple(dict.fromkeys(_tags_of(raw))), title=first_line.of(content))
            notes.append(Item("note", ident, at, ident, note_words(content)))
            if _PICTURE.search(content or ""):
                self.drawn_in.add(ident)
            for mark, text in _boxes(content):
                (open_boxes if mark == " " else ticked).append(Item("note", ident, at, ident, title=text))
        self._lists.update(notes=notes, tasks_open=open_boxes, tasks_done=ticked)

    def local(self, at: datetime | None) -> datetime | None:
        if at is None:
            return None
        return at.astimezone(self.zone) if at.tzinfo else at.replace(tzinfo=self.zone)

    def put(self, key: str, items: Iterable[Item]) -> None:
        self._lists[key] = list(items)

    def all(self, key: str) -> list[Item]:
        return self._lists.get(key, [])

    def lazily(self, key: str, make: Callable[[], list[Item]]) -> list[Item]:
        """A list that costs a real read, made the first time something asks for it."""
        if key not in self._lists:
            self._lists[key] = make()
        return self._lists[key]

    def days_of(self, key: str, listed: list[Item]) -> list[date | None]:
        """The day of each item of one list, worked out once: a page counts the same list over a dozen periods."""
        if key not in self._days:
            self._days[key] = [item.at.date() if item.at else None for item in listed]
        return self._days[key]

    def saying(self, word: str, session: Session) -> frozenset[int]:
        """The live notes that say `word`, or mention the person or place of that name."""
        return self._said(word, session)[0]

    def written(self, word: str, session: Session) -> str:
        """`word` with the capital every note writes it with ("Lisbon"), else as it was asked."""
        return self._said(word, session)[1] or word

    def called(self, word: str, session: Session) -> bool:
        """Whether a note mentions this person or place and does not say the name."""
        return self._said(word, session)[2]

    def _said(self, word: str, session: Session) -> tuple[frozenset[int], str, bool]:
        found = self._words.get(word.lower())
        if found is None:
            said = re.compile(rf"(?<!\w){re.escape(word)}(?:s|es)?(?!\w)", re.I)
            rows = session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(select(Entry.id).where(Entry.is_private.is_(False)))))
            held = {ident: match[0][: len(word)] for ident, content in rows if ident in self.facts and (match := said.search(content or ""))}
            forms = set(held.values())
            #: A person or a place is mentioned where the page counts them, called by another name there or not.
            name = next((name for name in self.names if name.lower() == word.lower()), "")
            called = {ident for ident, facts in self.facts.items() if name in facts.names} if name else set()
            capital = min(forms) if forms and not any(form.islower() for form in forms) else name if not forms else ""
            found = self._words[word.lower()] = (frozenset(held.keys() | called), capital, bool(called - held.keys()))
        return found


_PICTURE = re.compile(r"!\[[^\]\n]*\]\([^)\s]")


def _boxes(content: str | None) -> list[tuple[str, str]]:
    text = content or ""
    if "[" not in text:
        return []
    out = []
    for match in notebook_tasks.BOX.finditer(text):
        line = text[match.end() : text.find("\n", match.end()) if text.find("\n", match.end()) >= 0 else len(text)]
        out.append((match.group(1).lower(), line.strip()[:200]))
    return out


def _links(book: Book, session: Session) -> None:
    rows = session.execute(select(EntryLink.id, EntryLink.source_entry_id, EntryLink.target_entry_id, EntryLink.created_at)).all()
    kept = [row for row in rows if row[1] in book.facts and row[2] in book.facts]
    joined = Counter(end for row in kept for end in {row[1], row[2]})
    book.put("links", (Item("link", ident, book.local(at), near, due=None, title=str(far)) for ident, near, far, at in kept))
    book.put("unlinked", (item for item in book.all("notes") if item.id not in joined))
    book.put("linked", (replace(item, weight=joined[item.id]) for item in book.all("notes") if item.id in joined))
    #: A category is not a tie the person made (every note is filed as it is saved), so a link or a tag is.
    book.put("loose", (item for item in book.all("unlinked") if not book.facts[item.id].tags))


#: The kinds of name the page has a section for; a project or a thing is a subject like any other.
NAME_KINDS = ("person", "place")


def _names(book: Book, session: Session) -> None:
    rows = session.execute(
        select(EntityMention.entry_id, Entity.name, Entity.kind)
        .join(Entity, Entity.id == EntityMention.entity_id)
        .where(Entity.merged_into.is_(None), Entity.kind.in_(NAME_KINDS))
    )
    held: dict[int, list[str]] = {}
    for note, name, kind in rows:
        if note in book.facts:
            book.names[name] = kind
            held.setdefault(note, []).append(name)
    for note, names in held.items():
        book.facts[note] = replace(book.facts[note], names=tuple(sorted(set(names))))


def _revisions(book: Book, session: Session) -> None:
    """Edits, each as the note it changed and the words it added. `EntryRevision` keeps each text an edit replaced, so
    an edit's gain is what came after it less what it replaced; a trim adds nothing. Rapid saves the app folded into
    one are one edit here, so the words are a floor."""
    words = {item.id: item.weight for item in book.all("notes")}
    chain: dict[int, list[tuple[datetime | None, int]]] = {}
    for note, at, content in session.execute(
        select(EntryRevision.entry_id, EntryRevision.created_at, EntryRevision.content).order_by(EntryRevision.entry_id, EntryRevision.id)
    ):
        if note in words:
            chain.setdefault(note, []).append((book.local(at), note_words(content)))
    made = {item.id: item.at for item in book.all("notes")}
    edits = []
    for note, steps in chain.items():
        after = [count for _, count in steps[1:]] + [words[note]]
        edits += [Item("note", note, at, note, max(0, then - before)) for (at, before), then in zip(steps, after, strict=True)]
    book.put("edited", edits)
    book.put("words_added", (e for e in edits if e.weight and e.at and made[e.id] and e.at.date() > made[e.id].date()))


def _reminders(book: Book, session: Session) -> None:
    #: Off the table itself: a session that reads for the AI is shown no private document (`core/ai_reads.py`).
    private_docs = set(session.scalars(select(Document.__table__.c.id).where(Document.__table__.c.is_private.is_(True))))
    hidden = set(session.scalars(select(Entry.id).where(Entry.is_private.is_(True))))
    made, done, late, on_time, still, overdue = [], [], [], [], [], []
    for r in session.scalars(select(Reminder).order_by(Reminder.due_at, Reminder.id)):
        if r.entry_id in hidden or r.document_id in private_docs:
            continue
        due, note = book.local(r.due_at), r.entry_id or 0
        one = Item("reminder", r.id, book.local(r.created_at), note, title=r.text or "", due=due)
        made.append(one)
        if not r.done:
            still.append(replace(one, at=due))
            if due and due < book.now:
                overdue.append(replace(one, at=due))
            continue
        ticked = replace(one, at=book.local(r.done_at))
        done.append(ticked)
        if ticked.at and due:
            #: A day is the grain a person keeps a reminder to: ticked off that evening is not late.
            (late if ticked.at.date() > due.date() else on_time).append(ticked)
    book.put("reminders", made)
    book.put("reminders_done", done)
    book.put("reminders_late", late)
    book.put("reminders_on_time", on_time)
    book.put("reminders_open", still)
    book.put("reminders_overdue", overdue)
    book.put("reminders_due", (replace(item, at=item.due) for item in made))
    book.put("reminders_waiting", (replace(item, at=item.due) for item in book.all("reminders_open")))


def _goals(book: Book, session: Session) -> None:
    goals = session.scalars(select(Goal).where(Goal.kind == "goal").order_by(Goal.id)).all()
    named = {g.id: g.title for g in goals}
    book.put("goals", (Item("goal", g.id, book.local(g.created_at), title=g.title) for g in goals))
    book.put("goals_done", (Item("goal", g.id, book.local(g.done_at), title=g.title) for g in goals if g.done_at))
    book.put("goals_open", (Item("goal", g.id, book.local(g.created_at), title=g.title) for g in goals if not g.done_at))
    steps: dict[int, list[GoalItem]] = {ident: [] for ident in named}
    for step in session.scalars(select(GoalItem).order_by(GoalItem.done_at, GoalItem.id)):
        if step.goal_id in steps:
            steps[step.goal_id].append(step)
    book.progress = {ident: goals_repo.progress(found) for ident, found in steps.items()}
    book.put("steps_done", (Item("step", s.id, book.local(s.done_at), title=s.text) for found in steps.values() for s in found if s.done_at))


def _documents(book: Book, session: Session) -> None:
    sets = {d.id for d in study_repo.marked_rows(session, live_only=False) if study_repo.record_of(d.properties)}
    documents, code = [], []
    rows = session.execute(
        select(Document.id, Document.title, Document.file_type, Document.created_at, func.length(Document.content)).where(
            Document.is_private.is_(False), Document.archived_at.is_(None)
        ).order_by(Document.created_at, Document.id)
    )
    for ident, title, kind, at, size in rows:
        if ident not in sets:
            (code if filetypes.is_code(kind) else documents).append(Item("document", ident, book.local(at), title=title or "Untitled", weight=size or 0))
    book.put("documents", documents)
    book.put("code", code)


def _tasks(book: Book, session: Session) -> None:
    """A document's boxes and a goal's steps are tasks beside the notes' own, as in "show my open tasks" (`open_work`),
    so the list Chat shows and this count are of the same things."""
    lists: dict[str, list[Item]] = {"tasks_open": book.all("tasks_open"), "tasks_done": book.all("tasks_done")}
    texts = select(Document.id, Document.content, Document.created_at).where(
        Document.is_private.is_(False), Document.archived_at.is_(None), Document.file_type == "md", Document.content.contains("] ")
    )
    for ident, content, at in session.execute(texts.order_by(Document.created_at, Document.id)):
        for mark, text in _boxes(content):
            lists["tasks_open" if mark == " " else "tasks_done"].append(Item("document", ident, book.local(at), title=text))
    steps = session.execute(select(GoalItem, Goal.done_at).join(Goal, Goal.id == GoalItem.goal_id).order_by(GoalItem.created_at, GoalItem.id))
    for step, reached in steps:
        if step.done_at or not reached:  # what was left of a goal once reached is not still to do
            lists["tasks_done" if step.done_at else "tasks_open"].append(Item("step", step.id, book.local(step.created_at), title=step.text))


_MAP = re.compile(r'"type":\s*"map"')


def _boards(book: Book, session: Session) -> None:
    from tessellate.entry import private_board  # noqa: PLC0415

    rows = session.execute(
        select(Entry.id, Entry.content, Entry.created_at, private_board.SETTINGS_COLUMN).where(
            Entry.is_board.is_(True), Entry.is_deleted.is_(False), Entry.deleted_at.is_(None), Entry.is_private.is_(False), Entry.archived_at.is_(None)
        ).order_by(Entry.created_at, Entry.id)
    )
    boards, maps = [], []
    for ident, content, at, settings in rows:
        title = next(iter((content or "").strip().splitlines()), "").lstrip("# ")
        (maps if _MAP.search(settings or "") else boards).append(Item("board", ident, book.local(at), title=title or "Untitled board"))
    book.put("boards", boards)
    book.put("maps", maps)


def _files(book: Book, session: Session) -> None:
    pictures, files = [], []
    for ident, note, name, mime, size, at in session.execute(
        select(Attachment.id, Attachment.entry_id, Attachment.filename, Attachment.mime, Attachment.size, Attachment.created_at)
    ):
        if note in book.facts:
            (pictures if (mime or "").startswith("image/") else files).append(Item("file", ident, book.local(at), note, size or 0, name))
    pictures.extend(
        Item("image", up.id, book.local(up.created_at), 0, up.size_bytes or 0, up.original_name or up.filename)
        for up in session.scalars(select(MediaUpload).where(MediaUpload.in_private_note.is_(False), MediaUpload.board_only.is_(False)))
    )
    _recordings(book, session)
    book.put("pictures", pictures)
    book.put("files", files)
    book.put("storage", (*pictures, *files, *book.all("recordings")))


def _recordings(book: Book, session: Session) -> None:
    hidden = set(session.scalars(select(Entry.id).where(Entry.is_private.is_(True))))
    kept = [r for r in session.scalars(select(Recording).where(Recording.source_id.is_(None))) if r.entry_id not in hidden]
    kept_as = [Item("recording", r.id, book.local(r.created_at), 0, r.size_bytes or 0, (r.title or "").strip() or "Untitled recording") for r in kept]
    book.put("recordings", kept_as)
    book.put("minutes", (replace(item, weight=r.duration_ms or 0) for item, r in zip(kept_as, kept, strict=True)))


def _chats(book: Book, session: Session) -> None:
    rows = session.scalars(select(Conversation).order_by(Conversation.created_at, Conversation.id))
    book.put("chats", (Item("chat", c.id, book.local(c.created_at), title=c.title or "Untitled chat") for c in rows if not getattr(c, "is_private", False)))


def _promises(book: Book, session: Session, state: str) -> list[Item]:
    from tessellate.ai import promises  # noqa: PLC0415

    out = []
    for one in promises.ledger(session).promises:
        now = one.state(book.now.date())
        if state and (now in ("open", "quiet")) != (state == "open") or state == "kept" and now != "settled":
            continue
        first = one.said[0]
        if first.entry_id in book.facts:
            out.append(Item("promise", one.id, book.local(one.settled_at if state == "kept" else first.at), first.entry_id, title=one.what))
    return out


def _opened(book: Book, session: Session) -> None:
    """How often each note was opened, a row for each note and day (`entry/opens.py`), and all the times one was used:
    opened, or read for an answer (`Entry.access_count`), which has no days."""
    rows = session.execute(select(EntryOpen.entry_id, EntryOpen.day, EntryOpen.count))
    days = [(note, date.fromisoformat(day), n) for note, day, n in rows if note in book.facts]
    book.put("opened", (Item("note", note, datetime.combine(day, time(12), book.zone), note, n or 0) for note, day, n in sorted(days, key=lambda row: row[1])))
    used = dict(session.execute(select(Entry.id, Entry.access_count).where(Entry.access_count > 0)).all())
    book.put("used", (replace(item, weight=used[item.id]) for item in book.all("notes") if item.id in used))


def _cards(book: Book, session: Session) -> None:
    """The review cards, by the review sheet's own rule (`repo/review.py`), and the filings waiting to be looked at."""
    cards = [Item("note", note, book.local(due), title=str(card), due=book.local(due)) for card, note, due in review.days(session)]
    book.put("cards", cards)
    book.put("cards_due", (card for card in cards if card.due and card.due <= book.now))
    waiting = set(session.scalars(select(Entry.id).outerjoin(Category, Category.id == Entry.category_id).where(filing_check.waiting())))
    book.put("to_check", (item for item in book.all("notes") if item.id in waiting))


#: The notes that hold something, by the list it is in: "how many notes have photos" is of the notes, not of the photos.
HOLDING = {"notes_pictures": "a picture", "notes_files": "a file", "notes_reminders": "a reminder", "notes_tasks": "an open task"}


def _holding(book: Book, key: str) -> list[Item]:
    held = {item.note for item in book.all({"notes_tasks": "tasks_open"}.get(key, key.removeprefix("notes_")))} | (book.drawn_in if key == "notes_pictures" else set())
    return [item for item in book.all("notes") if item.id in held]


# --- what is counted ------------------------------------------------------------


@dataclass(frozen=True)
class Thing:
    """One thing the page counts. `said` is how a count of it is put, `{n}` the count with its noun and `{in}` what it is
    kept to: `said` for a stretch of days, `held` for the whole notebook. `did` is one of them done, for "you last ...".
    `measure` is "count", or what the weights are. `through` names a list the thing is drawn out of ("tags" come out of
    notes)."""

    key: str
    one: str
    many: str
    said: str
    held: str
    did: str = ""
    measure: str = "count"
    through: str = ""
    noted: bool = False  # each item is read from a note, so a category, a tag or a word can narrow it
    load: Callable[[Book, Session], list[Item]] | None = field(default=None, compare=False)

    def noun(self, n: int) -> str:
        return self.one if n == 1 else self.many


_NOTES = {"through": "notes", "noted": True}
_THINGS = (
    Thing("notes", "note", "notes", "You wrote {n}{in}", "You have {n}{in}", "wrote a note", noted=True),
    Thing("words", "word", "words", "You wrote {n}{in}", "Your notes{in} hold {n}", "wrote a note", "words", **_NOTES),
    Thing("days", "day", "days", "You wrote on {n}{in}", "You have written on {n}{in}", "wrote a note", **_NOTES),
    *(
        Thing(key, f"note with {one}", f"notes with {one}", "You wrote {n}{in}", "You have {n}{in}", f"wrote a note with {one}", noted=True, load=lambda b, s, key=key: _holding(b, key))  # noqa: ARG005
        for key, one in HOLDING.items()
    ),
    Thing("edited", "note", "notes", "You edited {n}{in}", "You have edited {n}{in}", "edited a note", noted=True),
    Thing("words_added", "word", "words", "You added {n} to older notes{in}", "You have added {n} to older notes{in}", "added words to an older note", "words", noted=True),
    Thing("links", "link", "links", "You made {n} between your notes{in}", "You have {n} between your notes{in}", "linked two notes", noted=True),
    Thing("linked", "linked note", "linked notes", "You wrote {n}{in}", "You have {n}{in}", "wrote a note that is linked now", noted=True),
    Thing("unlinked", "note with no link", "notes with no link", "You wrote {n}{in}", "You have {n}{in}", "wrote a note that has no link", noted=True),
    Thing("loose", "note with no link and no tag", "notes with no link and no tag", "You wrote {n}{in}", "You have {n}{in}", "wrote a note with no link and no tag", noted=True),
    Thing("untagged", "note with no tag", "notes with no tag", "You wrote {n}{in}", "You have {n}{in}", "wrote a note that has no tag", **_NOTES),
    Thing("tagged", "note with a tag", "notes with a tag", "You wrote {n}{in}", "You have {n}{in}", "wrote a note that has a tag", **_NOTES),
    Thing("tags", "tag", "tags", "You used {n}{in}", "You use {n}{in}", "used a tag", **_NOTES),
    Thing("categories", "category", "categories", "You wrote in {n}{in}", "Your notes{in} are in {n}", "wrote in a category", **_NOTES),
    Thing("people", "person", "people", "The notes you wrote{in}{when} name {n}", "Your notes{in} name {n}", "named a person", **_NOTES),
    Thing("places", "place", "places", "The notes you wrote{in}{when} name {n}", "Your notes{in} name {n}", "named a place", **_NOTES),
    Thing("opened", "note", "notes", "You opened {n}{in}", "You have opened {n}{in}", "opened a note", noted=True),
    Thing("used", "note", "notes", "You opened or asked about {n}{in}", "You have opened or asked about {n}{in}", "used a note", noted=True),
    Thing("to_check", "note", "notes", "You wrote {n}{in} with a filing to check", "You have {n}{in} with a filing to check", "wrote a note with a filing to check", noted=True),
    Thing("cards", "review card", "review cards", "You have {n}{in} due", "You have {n}{in}", "had a review card due"),
    Thing("cards_due", "review card", "review cards", "You have {n}{in} due", "You have {n}{in} due now", "had a review card due"),
    Thing("tasks_open", "open task", "open tasks", "You wrote {n}{in}", "You have {n}{in}", "wrote a task that is still open", noted=True),
    Thing("tasks_done", "ticked task", "ticked tasks", "You wrote {n}{in}", "You have {n}{in}", "wrote a task that is ticked now", noted=True),
    Thing("reminders", "reminder", "reminders", "You made {n}{in}", "You have made {n}{in}", "made a reminder"),
    Thing("reminders_done", "reminder", "reminders", "You finished {n}{in}", "You have finished {n}{in}", "finished a reminder"),
    Thing("reminders_on_time", "reminder", "reminders", "You finished {n}{in} on time", "You have finished {n}{in} on time", "finished a reminder on time"),
    Thing("reminders_late", "reminder", "reminders", "You finished {n}{in} late", "You have finished {n}{in} late", "finished a reminder late"),
    Thing("reminders_open", "open reminder", "open reminders", "You have {n}{in} due", "You have {n}{in}", "had an open reminder due"),
    Thing("reminders_overdue", "overdue reminder", "overdue reminders", "You have {n}{in} due", "You have {n}{in}", "had a reminder due that is still open"),
    Thing("reminders_waiting", "reminder", "reminders", "You have {n}{in} due", "You have {n}{in} due", "had a reminder due"),
    Thing("reminders_due", "reminder", "reminders", "You had {n}{in} due", "You have had {n}{in} due", "had a reminder due"),
    Thing("goals", "goal", "goals", "You set {n}", "You have {n}", "set a goal"),
    Thing("goals_done", "goal", "goals", "You finished {n}", "You have finished {n}", "finished a goal"),
    Thing("goals_open", "open goal", "open goals", "You set {n}", "You have {n}", "set a goal that is still open"),
    Thing("steps_done", "goal step", "goal steps", "You finished {n}", "You have finished {n}", "finished a goal step"),
    Thing("promises", "promise", "promises", "The notes you wrote{in}{when} record {n}", "Your notes{in} record {n}", "recorded a promise", noted=True, load=lambda b, s: _promises(b, s, "")),
    Thing("promises_open", "open promise", "open promises", "The notes you wrote{in}{when} record {n}", "Your notes{in} record {n}", "recorded a promise that is still open", noted=True, load=lambda b, s: _promises(b, s, "open")),
    Thing("promises_kept", "promise", "promises", "You kept {n}{in}", "You have kept {n}{in}", "kept a promise", noted=True, load=lambda b, s: _promises(b, s, "kept")),
    Thing("documents", "document", "documents", "You made {n}", "You have {n}", "made a document"),
    Thing("code", "code file", "code files", "You made {n}", "You have {n}", "made a code file"),
    Thing("boards", "board", "boards", "You made {n}", "You have {n}", "made a board"),
    Thing("maps", "mind map", "mind maps", "You made {n}", "You have {n}", "made a mind map"),
    Thing("pictures", "picture", "pictures", "You added {n}{in}", "You have {n}{in}", "added a picture"),
    Thing("files", "file", "files", "You added {n}{in}", "You have {n}{in}", "added a file"),
    Thing("recordings", "recording", "recordings", "You made {n}", "You have {n}", "made a recording"),
    Thing("minutes", "minute of recording", "minutes of recording", "You made {n}", "You have {n}", "made a recording", "minutes"),
    Thing("storage", "", "", "The pictures, files and recordings you added take {n}", "Your pictures, files and recordings take {n}", "added a picture, file or recording", "bytes"),
    Thing("chats", "chat", "chats", "You started {n}", "You have {n}", "started a chat"),
)
THINGS = {thing.key: thing for thing in _THINGS}

#: What a thing drawn out of notes shows of each: its own name, and the narrowing that keeps to it.
DRAWN: dict[str, tuple[str, Callable[[NoteFacts, Book], Iterable[str]]]] = {
    "tags": ("tag", lambda facts, book: facts.tags),
    "categories": ("category", lambda facts, book: (facts.category,)),
    "people": ("name", lambda facts, book: (n for n in facts.names if book.names.get(n) == "person")),
    "places": ("name", lambda facts, book: (n for n in facts.names if book.names.get(n) == "place")),
}
#: Many edits to one note are one note edited.
ONCE = frozenset(("edited", "opened"))


def items(book: Book, session: Session, key: str, period: Period | None = None, narrow: Narrow = Narrow()) -> list[Item]:
    """The items one count is of, in the order they happened. The one place a period or a narrowing is applied."""
    thing = THINGS[key]
    base = book.lazily(key, lambda: thing.load(book, session)) if thing.load else book.all(thing.through or key)
    found = base if period is None else _within(base, book.days_of(key, base), period)
    found = [item for item in found if _kept(item, narrow, book, session)] if narrow.of_time or narrow.of_note else list(found)
    made = _untagged if key in ("tagged", "untagged") else _days if key == "days" else _drawn if key in DRAWN else _once if key in ONCE else None
    return made(key, found, book) if made else found


def _untagged(key: str, found: list[Item], book: Book) -> list[Item]:
    return [item for item in found if bool(book.facts[item.id].tags) == (key == "tagged")]


def _days(_key: str, found: list[Item], book: Book) -> list[Item]:
    made = Counter(item.at.date() for item in found if item.at)
    return [Item("day", day.isoformat(), datetime.combine(day, time(0), book.zone), weight=n) for day, n in sorted(made.items())]


def _drawn(key: str, found: list[Item], book: Book) -> list[Item]:
    kind, drawn = DRAWN[key]
    counts = Counter(name for item in found for name in drawn(book.facts[item.note], book))
    return [Item(kind, name, weight=n, title=name) for name, n in ranked(counts)]


def _once(_key: str, found: list[Item], _book: Book) -> list[Item]:
    """Each note once, as it last was, with the weight of all its rows: a note opened on two days was opened that often."""
    total: Counter = Counter()
    last = {}
    for item in found:
        total[item.id] += item.weight
        last[item.id] = item
    return [replace(item, weight=total[item.id]) for item in last.values()]


def _within(base: list[Item], days: list[date | None], period: Period) -> list[Item]:
    return [item for item, day in zip(base, days, strict=True) if period.holds(day)]


def _kept(item: Item, narrow: Narrow, book: Book, session: Session) -> bool:
    return (not narrow.of_time or _at_that_time(item.at, narrow)) and (not narrow.of_note or _in_that_note(item.note, narrow, book, session))


def _at_that_time(at: datetime | None, narrow: Narrow) -> bool:
    return at is not None and (not narrow.weekdays or at.weekday() in narrow.weekdays) and (not narrow.hours or at.hour in narrow.hours)


def _in_that_note(note: int, narrow: Narrow, book: Book, session: Session) -> bool:
    facts = book.facts.get(note)
    if facts is None:
        return False
    return (
        (not narrow.category or facts.category == narrow.category)
        and (not narrow.tag or narrow.tag in facts.tags)
        and (not narrow.name or narrow.name in facts.names)
        and (not narrow.word or note in book.saying(narrow.word, session))
        and (not narrow.filed or facts.filed_as(narrow.filed))
    )


def ranked(counts: Counter) -> list[tuple[str, int]]:
    """Most first, names in order where they tie, so the same notebook says the same thing twice."""
    return sorted(counts.items(), key=lambda row: (-row[1], row[0].casefold()))


def value(thing: Thing, found: list[Item]) -> int:
    """What a list of items comes to in the thing's own measure."""
    if thing.measure == "count":
        return len(found)
    total = sum(item.weight for item in found)
    return round(total / 60000) if thing.measure == "minutes" else total


#: Every table a list is read from: a write to any of them is a new book.
_READ = (
    Entry, Category, EntryLink, EntryRevision, Entity, EntityMention, Reminder, Goal, GoalItem,
    Document, Attachment, MediaUpload, Recording, Conversation, EntryOpen, ReviewCard,
)
#: A title or a promise is the note's own words, so a sealed note's go with every other memory of them.
_BOOKS = text_memo.Rows(4)
#: One book is built at a time: the dashboard asks for the widgets and the week together, and each built the whole
#: book, side by side, on the one interpreter (L-general-5706). Only statistics reads wait on it, never a warm-up.
_BUILDING = threading.Lock()


def book(session: Session, now: datetime) -> Book:
    """The notebook's lists as they stand, from memory while nothing they are read from has been written. A reminder
    turns overdue on the minute, so the open ones are read again when the next is due, and a review card with them."""
    where = (scope(session), str(now.tzinfo))
    seen = (tuple(writes(model) for model in _READ), session.execute(select(func.count(Entry.id), func.max(Entry.updated_at))).one(), now.date())
    with _BUILDING:
        held = _BOOKS.get(where)
        if held and held[0] == seen and not _due_since(held[1], now):
            return held[1]
        return _BOOKS.put(where, (seen, Book(session, now)))[1]


def _due_since(held: Book, now: datetime) -> bool:
    return any(item.due and held.now <= item.due < now for key in ("reminders_open", "cards") for item in held.all(key)) or now < held.now
