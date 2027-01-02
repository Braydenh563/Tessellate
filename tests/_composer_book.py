"""A made-up notebook holding one of every kind of thing the app keeps, for the measured set of composer questions
(`_composer_asked.py`; L-chat-3660, L-chat-3661).

The rows below are the truth: `add` writes them to a database and `notes(...)`, `Rows` and the lists count them by plain
comparison, with nothing of the app's, so an expected answer never comes from the code under test. The clock is `NOW`,
a Wednesday in Sydney. Beside them sit private things no answer may hold (`SECRETS`), and archived, binned and half
written ones (`ASIDE`) that belong in no list or count.

Not named `test_*.py` on purpose, as `_app_js.py`."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo

from sqlalchemy import text

from tessellate.core import cjk

ZONE = ZoneInfo("Australia/Sydney")
NOW = datetime(2026, 10, 14, 15, 0, tzinfo=ZONE)
TODAY = NOW.date()


def _at(said: str) -> datetime:
    return datetime.strptime(said, "%Y-%m-%d %H").replace(tzinfo=ZONE)


def _utc(at: datetime) -> datetime:
    return at.astimezone(timezone.utc)


class Note(NamedTuple):
    at: datetime
    name: str
    """The title, or for an untitled note the first words an answer may call it by."""
    text: str
    category: str
    tags: tuple[str, ...] = ()
    space: str = "default"
    pinned: bool = False
    source: str = ""
    opens: int = 0

    @property
    def words(self) -> int:
        """As the app says it counts them: the body's words, not the title line, a list's dash or a ticked box."""
        body = self.text.split("\n", 1)[1] if self.text.startswith("# ") and "\n" in self.text else "" if self.text.startswith("# ") else self.text
        return sum(any(c.isalnum() for c in token) and token != "[x]" for token in body.split())

    @property
    def day(self) -> str:
        return self.at.date().isoformat()


def _n(when: str, title: str, body: str, category: str = "", tags: str = "", **more) -> Note:  # noqa: ANN003
    said = f"# {title}\n\n{body}".strip() if title else body
    return Note(_at(when), title or " ".join(body.split()[:4]), said, category, tuple(tags.split()), **more)


NOTES = [
    _n("2025-05-12 09", "Lisbon first ideas", "Fly in May when the jacaranda is out. Lena knows a guest house in Alfama for 80 euros a night.", "Travel", "trip lisbon", opens=9),
    _n("2025-08-03 18", "Kettle descaling", "Half vinegar, half water, boil, leave an hour, rinse twice.", "Home", "cleaning"),
    _n("2025-11-20 08", "Bread that works", "500 g flour, 350 g water, 10 g salt, 4 g yeast. Overnight in the fridge. Bake at 230 degrees for 40 minutes, lid off for the last 15. Eat it warm with too much butter.", "Kitchen", "recipe bread", pinned=True, opens=31),
    _n("2026-01-06 07", "Marathon plan", "Goal is the October race in Hobart under four hours. Long run on Sunday, intervals on Wednesday, rest on Monday.", "Health", "running", pinned=True, opens=22),
    _n("2026-01-19 21", "Tomato varieties", "Black Krim split in the rain. Roma cropped best, about 6 kg from four plants. Try San Marzano next spring.", "Garden", "seeds tomato"),
    _n("2026-02-02 09", "Harbor launch plan", "Ship the Harbor app to the public on 30 October 2026. Three gates: beta feedback closed, pricing page signed off, support rota agreed. Priya owns pricing.", "Work", "harbor launch", space="studio", opens=27),
    _n("2026-02-11 10", "Harbor pricing", "Priya wants two plans, 9 dollars and 19 dollars a month. Tom thinks one plan at 12 dollars is easier to explain. Decided: two plans.", "Work", "harbor pricing", space="studio", opens=12),
    _n("2026-02-27 16", "Harbor beta feedback", "Eleven testers. The most common complaint is slow sync on older phones. Two people asked for dark mode. Nobody used the export.", "Work", "harbor feedback", space="studio"),
    _n("2026-03-04 20", "Deep Work", "Cal Newport argues that long unbroken focus is rare and valuable. His rule: schedule every minute of the day.", "Reading", "book focus", source="https://example.org/deep-work"),
    _n("2026-03-08 11", "Compost ratio", "Three parts brown to one part green. Turn it every two weeks. It smells when it is too wet: add cardboard.", "Garden", "compost"),
    _n("2026-03-15 19", "Sourdough starter", "Feed it equal weights of flour and water every day. Named it Gerald. Keep it in the fridge when away.", "Kitchen", "bread"),
    _n("2026-04-02 08", "Dentist", "Check-up with Dr Okafor. She said to wear the night guard and come back in six months.", "Health", "dentist"),
    _n("2026-04-18 13", "Ladder safety", "", "Home"),
    _n("2026-05-05 09", "Standup notes", "Tom is stuck on the sync bug. Priya presents pricing on Thursday. I take the support rota.", "Work", "harbor meeting", space="studio"),
    _n("2026-05-21 22", "", "why do I always buy basil and then let it die on the windowsill", "Garden"),
    _n("2026-06-03 09", "Car service", "Rego is due in November. The mechanic replaced the front brake pads for 420 dollars and said the tyres have a year left.", "Home", "car money"),
    _n("2026-06-14 18", "Lisbon itinerary", "Day one Alfama and the castle. Day two Belem for the tower and custard tarts. Day three the train to Sintra. Lena joins on day two.", "Travel", "trip lisbon", opens=15),
    _n("2026-06-15 07", "Packing list", "- [x] passport\n- [ ] plug adapter\n- [ ] sunscreen\n- [x] rain jacket", "Travel", "trip"),
    _n("2026-07-01 20", "Atomic Habits", "James Clear: make it obvious, attractive, easy and satisfying. Habit stacking ties a new habit to an old one. Better than Deep Work on the how, weaker on the why.", "Reading", "book habits"),
    _n("2026-07-09 12", "", "Call the plumber about the slow drain, his number is on the fridge", "Home", "plumbing"),
    _n("2026-07-22 17", "Knee pain", "Left knee aches after long runs. The physio, Marcus, gave me three exercises: step downs, bridges and calf raises. Twice a day for six weeks.", "Health", "running injury"),
    _n("2026-08-08 10", "Electric bikes compared", "The Tern is 5200 dollars and folds. The Riese carries two kids but weighs 28 kg and costs 7900 dollars. Leaning to the Tern.", "", "bike money", source="https://example.org/ebikes"),
    _n("2026-08-16 09", "Winter pruning", "Pruned the apple and the plum. Leave the cherry until summer or it gets silver leaf.", "Garden", "pruning"),
    _n("2026-08-30 21", "Gift ideas", "Mum: a good apron. Lena: the ceramics class. Tom: anything but socks.", ""),
    _n("2026-09-02 09", "Support rota", "Harbor support is me on Monday and Tuesday, Tom on Wednesday, Priya on Thursday and Friday. Weekends are email only.", "Work", "harbor", space="studio"),
    _n("2026-09-09 08", "Seed order", "Ordered San Marzano, basil and rainbow chard from the co-op. Came to 34 dollars.", "Garden", "seeds tomato money"),
    _n("2026-09-18 19", "Half marathon result", "1 hour 52 in the wind. Went out too fast. Knee was fine.", "Health", "running"),
    _n("2026-09-27 15", "Pizza dough", "Same as the bread but 65 percent water and a spoon of oil. Rest it for two days. Hot stone, 7 minutes.", "Kitchen", "recipe"),
    _n("2026-10-01 09", "Harbor launch checklist", "- [x] beta feedback closed\n- [ ] pricing page signed off\n- [x] support rota agreed\n- [ ] press email", "Work", "harbor launch", space="studio", opens=8),
    _n("2026-10-05 10", "Taper week", "Two easy runs and a lot of sleep. No new shoes. Pasta on Friday.", "Health", "running"),
    _n("2026-10-07 21", "Thinking in Systems", "Donella Meadows. Look for the stocks, the flows and the feedback loops before you touch anything.", "Reading", "book"),
    _n("2026-10-08 08", "Balcony watering", "Every second day until November, then daily. The drip line on the left is blocked.", "Garden"),
    _n("2026-10-11 16", "", "Moving the desk to the window made the afternoon so much better", ""),
    _n("2026-10-12 09", "Harbor press email", "Draft: Harbor keeps a small team's plans in one calm place. Ask Priya for the logo files.", "Work", "harbor", space="studio"),
    _n("2026-10-13 07", "Hobart logistics", "Flight on Friday night, the race is on Sunday 18 October at 7 am. Bib pickup is Saturday at the town hall. Marcus said tape the knee.", "Health", "running trip"),
    _n("2026-10-13 20", "Tax things", "", ""),
    _n("2026-10-14 08", "Tern test ride", "Rode the Tern to work. Smooth, but the seat is hard. The shop will hold it until Saturday.", "", "bike"),
]
#: Which notes are joined, by title, when, and why.
LINKS = [
    ("Harbor launch plan", "Harbor pricing", "2026-02-11 11", "the price is a gate"),
    ("Harbor launch plan", "Harbor beta feedback", "2026-02-27 17", "feedback is a gate"),
    ("Harbor launch plan", "Harbor launch checklist", "2026-10-01 10", ""),
    ("Harbor launch plan", "Support rota", "2026-09-02 10", ""),
    ("Lisbon first ideas", "Lisbon itinerary", "2026-06-14 19", "same trip"),
    ("Bread that works", "Sourdough starter", "2026-03-15 20", ""),
    ("Bread that works", "Pizza dough", "2026-09-27 16", ""),
    ("Marathon plan", "Hobart logistics", "2026-10-13 08", "the race"),
    ("Marathon plan", "Knee pain", "2026-07-22 18", ""),
    ("Deep Work", "Atomic Habits", "2026-07-01 21", "both on focus"),
    ("Tomato varieties", "Seed order", "2026-09-09 09", ""),
    ("Electric bikes compared", "Tern test ride", "2026-10-14 09", ""),
]


class Task(NamedTuple):
    text: str
    made: datetime
    due: datetime
    done: datetime | None = None
    priority: str = "normal"
    recurring: str = "none"
    kind: str = "reminder"
    location: str = ""
    note: str = ""


REMINDERS = [
    Task("Renew the passport", _at("2026-04-01 09"), _at("2026-05-01 09"), _at("2026-04-28 12"), "high"),
    Task("Book the Lisbon flights", _at("2026-06-14 19"), _at("2026-07-01 09"), _at("2026-07-03 20"), "high", note="Lisbon itinerary"),
    Task("Descale the kettle", _at("2026-07-10 09"), _at("2026-08-10 09"), _at("2026-08-10 18"), recurring="monthly"),
    Task("Send the pricing page to Priya", _at("2026-10-01 09"), _at("2026-10-09 09"), None, "high", note="Harbor pricing"),
    Task("Buy knee tape", _at("2026-10-05 09"), _at("2026-10-12 17"), None),
    Task("Water the balcony", _at("2026-10-08 09"), _at("2026-10-14 18"), None, "low", "daily", note="Balcony watering"),
    Task("Pay the rego", _at("2026-06-03 10"), _at("2026-11-12 09"), None, "high", note="Car service"),
    Task("Dentist check-up", _at("2026-04-02 09"), _at("2026-10-20 14"), None, kind="event", location="12 Station Street", note="Dentist"),
    Task("Hobart marathon", _at("2026-01-06 08"), _at("2026-10-18 07"), None, kind="event", location="Hobart"),
    Task("Ring the plumber", _at("2026-07-09 13"), _at("2026-10-15 10"), None),
    Task("Team dinner", _at("2026-10-02 09"), _at("2026-10-23 19"), None, kind="event"),
]


class Doc(NamedTuple):
    at: datetime
    title: str
    text: str
    type: str = "md"
    tags: tuple[str, ...] = ()
    category: str = ""

    @property
    def words(self) -> int:
        """As the Library and the editor's dock count a document (`cjk.prose_word_count`), so an answer's sum is theirs."""
        return cjk.prose_word_count(self.text)


DOCUMENTS = [
    Doc(_at("2026-02-03 09"), "Harbor one pager", "Harbor is a planner for small teams. " * 30, "md", ("harbor",), "Work"),
    Doc(_at("2026-06-20 09"), "Trip budget", "Flights 1900 dollars. Beds 640 euros. " * 12, "md", ("trip",), "Travel"),
    Doc(_at("2026-08-11 09"), "Letter to the council", "The footpath on Station Street floods whenever it rains. " * 9, "md"),
    Doc(_at("2026-10-02 09"), "Race day notes", "Start slow and drink at every table. " * 5, "md", ("running",), "Health"),
]
CODE = [
    Doc(_at("2026-03-01 09"), "sync_check.py", "def check(rows):\n    return [r for r in rows if r.stale]\n", "py"),
    Doc(_at("2026-09-20 09"), "pace.js", "const pace = (km, min) => min / km;\n", "js"),
]


class Board(NamedTuple):
    at: datetime
    name: str
    cards: tuple[str, ...] = ()


BOARDS = [
    Board(_at("2026-04-10 09"), "Harbor roadmap", ("Harbor launch plan", "Harbor pricing", "Harbor beta feedback")),
    Board(_at("2026-08-20 09"), "Garden layout", ("Tomato varieties",)),
    Board(_at("2026-10-10 09"), "Kitchen sketch"),
]
MAPS = [Board(_at("2026-05-30 09"), "Book ideas map"), Board(_at("2026-09-12 09"), "Career map")]


class File(NamedTuple):
    at: datetime
    name: str
    mime: str
    size: int
    note: str
    caption: str = ""


FILES = [
    File(_at("2026-06-14 19"), "alfama-street.jpg", "image/jpeg", 2_400_000, "Lisbon itinerary", "a steep street with a yellow tram"),
    File(_at("2026-06-14 20"), "belem-tower.jpg", "image/jpeg", 3_100_000, "Lisbon itinerary"),
    File(_at("2026-06-03 11"), "brake-invoice.pdf", "application/pdf", 180_000, "Car service"),
    File(_at("2026-08-08 11"), "tern-brochure.pdf", "application/pdf", 5_600_000, "Electric bikes compared"),
    File(_at("2026-10-13 08"), "race-map.png", "image/png", 900_000, "Hobart logistics", "the marathon route"),
]


class Sound(NamedTuple):
    at: datetime
    title: str
    seconds: int
    size: int
    note: str = ""


RECORDINGS = [
    Sound(_at("2026-05-05 09"), "Standup 5 May", 760, 6_000_000, "Standup notes"),
    Sound(_at("2026-08-01 18"), "Birdsong in the garden", 95, 800_000),
    Sound(_at("2026-10-06 10"), "Call with Priya", 1840, 14_000_000),
]


class Person(NamedTuple):
    name: str
    description: str
    phone: str = ""
    email: str = ""
    birthday: str = ""


CONTACTS = [
    Person("Priya Raman", "Product lead at Harbor", "0400 111 222", "priya@example.org", "1990-11-03"),
    Person("Tom Becker", "Engineer at Harbor", "", "tom@example.org"),
    Person("Lena Costa", "Friend in Lisbon", "0400 333 444", "", "1988-06-21"),
    Person("Marcus Webb", "Physio"),
]


class Aim(NamedTuple):
    title: str
    made: datetime
    target: str = ""
    done: datetime | None = None
    kind: str = "goal"
    items: tuple[tuple[str, bool], ...] = ()


GOALS = [
    Aim("Run a marathon under four hours", _at("2026-01-06 08"), "2026-10-18", None, "goal", (("Run 30 km", True), ("Do a half marathon", True), ("Race in Hobart", False))),
    Aim("Launch Harbor", _at("2026-02-02 10"), "2026-10-30", None, "goal", (("Close the beta", True), ("Sign off pricing", False))),
    Aim("Read twelve books", _at("2026-01-02 09"), "2026-12-31"),
    Aim("Paint the shed", _at("2026-03-10 09"), "", _at("2026-08-30 17")),
]


class Mark(NamedTuple):
    at: datetime
    title: str
    url: str
    read: bool = False
    group: str = ""
    tags: str = ""
    pinned: bool = False


BOOKMARKS = [
    Mark(_at("2026-03-02 09"), "Sourdough hydration chart", "https://example.org/hydration", True, "Cooking", "bread"),
    Mark(_at("2026-07-14 09"), "Physio knee exercises", "https://example.org/knee", False, "Health"),
    Mark(_at("2026-08-07 09"), "Tern bikes", "https://example.org/tern", True, "", "bike", True),
    Mark(_at("2026-09-30 09"), "Launch day guide", "https://example.org/launch", False, "Work", "harbor"),
    Mark(_at("2026-10-12 20"), "Sintra day trip", "https://example.org/sintra"),
]


class Chat(NamedTuple):
    at: datetime
    title: str
    turns: int
    folder: str = ""


CHATS = [
    Chat(_at("2026-08-08 12"), "Which bike should I buy", 6, "Shopping"),
    Chat(_at("2026-09-21 20"), "Taper advice", 3),
    Chat(_at("2026-10-12 10"), "Press email wording", 9, "Harbor"),
]
SPACES = {"studio": "Studio"}
#: The spaces a new notebook opens with (`core/database_manager.py`); the test holds this against the rows.
BUILT_IN_SPACES = ("Default space", "Work", "Personal", "Projects")
CATEGORIES = sorted({n.category for n in NOTES if n.category}) + ["Music"]
"""Music holds nothing, for "which category is empty"."""
TAGS = sorted({t for n in NOTES for t in n.tags})
#: A word of these in any answer is a leak.
SECRETS = ("Zanzibar", "zinfandel", "Zelda")
#: Archived, binned and unfinished: no list of notes, bookmarks or goals holds one.
ASIDE = ("Old roof quote", "Rug measurements", "Half a thought", "Broken page", "Learn the oboe")


def notes(first: str = "", last: str = "", *, tag: str = "", category: str | None = None, says: str = "", keep=None) -> list[Note]:  # noqa: ANN001
    """The rows between two days, both in it, by plain comparison."""
    return [
        n for n in NOTES
        if (not first or first <= n.day <= (last or first)) and (not tag or tag in n.tags) and (category is None or n.category == category)
        and (not says or says.lower() in n.text.lower()) and (keep is None or keep(n))
    ]


def linked(name: str) -> list[str]:
    return [b if a == name else a for a, b, *_ in LINKS if name in (a, b)]


def add(session) -> None:  # noqa: ANN001
    from tessellate.core import deps
    from tessellate.core import database as db
    from tessellate.core.database_contacts import Contact
    from tessellate.core.database_models_more import Document, Recording, WhiteboardNode

    deps.get_config().set_preference("timezone", "Australia/Sydney")  # as the page reports it on its first load
    category = {name: db.Category(name=name) for name in CATEGORIES}
    person = {p.name.split()[0]: db.Entity(name=p.name.split()[0], kind="person") for p in CONTACTS}
    session.add_all([*category.values(), *person.values(), *(db.Space(id=i, name=name) for i, name in SPACES.items())])
    session.flush()

    def filed(name: str) -> int | None:
        return category[name].id if name else None

    made = {}
    for n in NOTES:
        made[n.name] = db.Entry(content=n.text, tags=json.dumps(n.tags), category_id=filed(n.category), workspace_id=n.space, pinned=n.pinned,
                                source_url=n.source or None, access_count=n.opens, created_at=_utc(n.at), updated_at=_utc(n.at))
    boards = {b.name: db.Entry(content=b.name, is_board=True, board_settings='{"type": "map"}' if b in MAPS else None, created_at=_utc(b.at), updated_at=_utc(b.at)) for b in [*BOARDS, *MAPS]}
    session.add_all([*made.values(), *boards.values()])
    session.flush()
    session.add_all(WhiteboardNode(board_id=boards[b.name].id, entry_id=made[c].id) for b in BOARDS for c in b.cards)
    session.add_all(db.EntityMention(entity_id=e.id, entry_id=made[n.name].id) for n in NOTES for who, e in person.items() if who in n.text)
    session.add_all(db.EntryLink(source_entry_id=made[a].id, target_entry_id=made[b].id, created_at=_utc(_at(at)), reason=why or None) for a, b, at, why in LINKS)
    session.add_all(
        db.Reminder(text=r.text, created_at=_utc(r.made), due_at=_utc(r.due), done=r.done is not None, done_at=_utc(r.done) if r.done else None, priority=r.priority,
                    recurring=r.recurring, kind=r.kind, location=r.location, entry_id=made[r.note].id if r.note else None)
        for r in REMINDERS
    )
    session.add_all(Document(title=d.title, content=d.text, file_type=d.type, tags=json.dumps(d.tags), category_id=filed(d.category), created_at=_utc(d.at), updated_at=_utc(d.at)) for d in [*DOCUMENTS, *CODE])
    session.add_all(db.Attachment(entry_id=made[f.note].id, filename=f.name, stored_name=f.name, mime=f.mime, size=f.size, caption=f.caption or None, created_at=_utc(f.at)) for f in FILES)
    session.add_all(Recording(title=r.title, filename=f"r{i}.webm", size_bytes=r.size, duration_ms=r.seconds * 1000, entry_id=made[r.note].id if r.note else None, state="ready", created_at=_utc(r.at), updated_at=_utc(r.at)) for i, r in enumerate(RECORDINGS))
    for p in CONTACTS:
        ways = [{"kind": kind, "label": "", "value": value} for kind, value in (("phone", p.phone), ("email", p.email)) if value]
        session.add(Contact(name=p.name, description=p.description, details=json.dumps(ways), birthday=p.birthday, entity_id=person[p.name.split()[0]].id, created_at=_utc(_at("2026-02-01 09"))))
    for g in GOALS:
        goal = db.Goal(title=g.title, kind=g.kind, target_date=g.target, done_at=_utc(g.done) if g.done else None, created_at=_utc(g.made))
        session.add(goal)
        session.flush()
        session.add_all(db.GoalItem(goal_id=goal.id, text=said, done_at=_utc(NOW) - timedelta(days=9) if done else None, created_at=_utc(g.made)) for said, done in g.items)
    session.add_all(db.Bookmark(url=m.url, title=m.title, is_read=m.read, group_name=m.group, tags=m.tags, pinned=m.pinned, created_at=_utc(m.at)) for m in BOOKMARKS)
    turns = [{"role": "user", "content": "a question"}, {"role": "assistant", "content": "an answer"}]
    session.add_all(db.Conversation(title=c.title, folder=c.folder, messages=json.dumps(turns * c.turns), created_at=_utc(c.at), updated_at=_utc(c.at)) for c in CHATS)
    _hidden(session, category["Work"].id, made["Harbor pricing"].id)
    session.commit()


def _hidden(session, category: int, linked_to: int) -> None:  # noqa: ANN001
    """Marked private in SQL: the app's own write would seal the words, and a leak of sealed words is no test of a leak."""
    from tessellate.core import database as db
    from tessellate.core.database_contacts import Contact
    from tessellate.core.database_models_more import Document

    at, before = _utc(_at("2026-10-13 10")), _utc(_at("2026-04-20 10"))
    private = db.Entry(content="# Zanzibar\n\nzinfandel harbor lisbon bread running", tags='["zinfandel"]', category_id=category, created_at=at, updated_at=at)
    plan = Document(title="Zanzibar plan", content="zinfandel harbor", file_type="md", created_at=at, updated_at=at)
    who, card = db.Entity(name="Zelda", kind="person"), Contact(name="Zelda Quist", description="zinfandel", created_at=at)
    session.add_all([
        private, plan, who, card,
        db.Entry(content="# Old roof quote\n\nharbor", tags='["harbor"]', category_id=category, archived_at=before, created_at=before),
        db.Entry(content="# Rug measurements\n\nharbor", tags="[]", category_id=category, is_deleted=True, deleted_at=before, created_at=before),
        db.Entry(content="Half a thought about bread", is_draft=True, created_at=before),
        db.Bookmark(url="https://example.org/z", title="Broken page", deleted_at=before, created_at=before),
        db.Goal(title="Learn the oboe", deleted_at=before, created_at=before),
    ])
    session.flush()
    session.add_all([
        db.EntityMention(entity_id=who.id, entry_id=private.id),
        db.EntryLink(source_entry_id=private.id, target_entry_id=linked_to, created_at=at),
        db.Attachment(entry_id=private.id, filename="Zanzibar.png", stored_name="z.png", mime="image/png", size=90_000_000, created_at=at),
        db.Reminder(text="Zanzibar", entry_id=private.id, due_at=at, done=True, done_at=at, created_at=at),
    ])
    session.flush()
    for table, row in (("entries", private), ("documents", plan), ("contacts", card)):
        session.execute(text({"entries": "UPDATE entries SET is_private = 1 WHERE id = :id", "documents": "UPDATE documents SET is_private = 1 WHERE id = :id",
                              "contacts": "UPDATE contacts SET is_private = 1 WHERE id = :id"}[table]), {"id": row.id})
