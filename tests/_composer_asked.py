"""The measured set: what people type at the composer, grouped in classes, each with what a right answer holds
(L-chat-3660, L-chat-3661). To add one, add a line: `ask("class", "the question", <what is right>)`, or
`talk("class", (question, right), (follow-on, right), ...)` for a string of turns.

What is right is worked out from the rows of `_composer_book.py` by plain comparison, never typed as a number and never
asked of the app. The builders: `Num` a figure the answer must open with, `Names` exactly these things of a kind,
`Top` the one of a kind named first, `Says` facts a true answer holds, `Lacks` an honest answer that it is not there.
A quarter of the set is held back (`held`, by a checksum of the question): a fix is judged on it and never written to it.

`COMPOSER_SCORES=<dir> pytest tests/test_composer_asked_1226.py -n 4`, then `python -m tests._composer_asked <dir> [class ...]`
prints the scores, and the misses of the classes named; a held-back miss is only counted.

Not named `test_*.py` on purpose."""

from __future__ import annotations

import json
import re
import sys
import zlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from tests import _composer_book as nb
from tests._stats_questions import numbers

N = nb.notes
KINDS: dict[str, list[str]] = {
    "note": [*(n.name for n in nb.NOTES), *nb.ASIDE],
    "reminder": [r.text for r in nb.REMINDERS],
    "document": [d.title for d in [*nb.DOCUMENTS, *nb.CODE]],
    "board": [b.name for b in [*nb.BOARDS, *nb.MAPS]],
    "file": [f.name for f in nb.FILES],
    "recording": [r.title for r in nb.RECORDINGS],
    "contact": [p.name for p in nb.CONTACTS],
    "goal": [*(g.title for g in nb.GOALS), *nb.ASIDE],
    "bookmark": [*(m.title for m in nb.BOOKMARKS), *nb.ASIDE],
    "chat": [c.title for c in nb.CHATS],
    "tag": nb.TAGS,
    "category": nb.CATEGORIES,
}


@dataclass(frozen=True)
class Right:
    n: frozenset[int] = frozenset()
    kind: str = ""
    names: tuple[str, ...] = ()
    lead: tuple[str, ...] = ()
    has: tuple[str, ...] = ()
    no: tuple[str, ...] = ()
    lacks: bool = False


def Num(n, *has: str, **more) -> Right:  # noqa: ANN001, ANN003, N802
    """The figure (or any of several, where two readings are both right)."""
    return Right(n=frozenset(n if isinstance(n, (set, frozenset)) else {n}), has=has, **more)


def Names(kind: str, names, *has: str, n: bool = False) -> Right:  # noqa: ANN001, N802
    """These things of the kind and no other of it; with `n`, their number too."""
    names = tuple(getattr(x, "name", x) for x in names)
    return Right(n=frozenset({len(names)}) if n else frozenset(), kind=kind, names=names, has=has)


def Top(kind: str, *lead: str, has: tuple[str, ...] = ()) -> Right:  # noqa: N802
    """The first of the kind named is one of `lead`."""
    return Right(kind=kind, lead=lead, has=has)


def Says(*has: str, no: tuple[str, ...] = ()) -> Right:  # noqa: N802
    return Right(has=has, no=no)


def Lacks(*has: str) -> Right:  # noqa: N802
    return Right(has=has, lacks=True)


@dataclass(frozen=True)
class Asked:
    group: str
    turns: tuple[tuple[str, Right], ...]
    on: str = "cs"
    """Where it is asked: c the Chat, s the Statistics page's ask box."""

    @property
    def held(self) -> bool:
        return zlib.crc32(self.turns[0][0].lower().encode()) % 4 == 0


ASKED: list[Asked] = []
#: Prose and acts are the Chat's; the Statistics box answers about the notebook as data.
CHAT_ONLY = {"know", "summary", "howto", "smalltalk", "act", "scope", "talk-prose"}


def ask(group: str, question: str, right: Right) -> None:
    ASKED.append(Asked(group, ((question, right),), "c" if group in CHAT_ONLY else "cs"))


def talk(group: str, *turns: tuple[str, Right]) -> None:
    ASKED.append(Asked(group, turns, "c" if group in CHAT_ONLY else "cs"))


# ---- the truth, by plain comparison
def by(rows, key, *, least: bool = False) -> str:  # noqa: ANN001
    """The name of the one row that leads; a tie is no question."""
    ranked = sorted(rows, key=key, reverse=not least)
    assert key(ranked[0]) != key(ranked[1]), "a tie is no question"
    return getattr(ranked[0], "name", "") or getattr(ranked[0], "title", "") or ranked[0].text


def about(total: float) -> set[int]:
    return {int(total), round(total)}


TITLED = [n for n in nb.NOTES if n.text.startswith("# ")]
UNTITLED = [n for n in nb.NOTES if not n.text.startswith("# ")]
EMPTY = [n for n in TITLED if "\n\n" not in n.text]
OPEN = [r for r in nb.REMINDERS if r.done is None]
DONE = [r for r in nb.REMINDERS if r.done]
LATE = [r for r in OPEN if r.due < nb.NOW]
TAGGED = Counter(t for n in nb.NOTES for t in n.tags)
FILED = Counter(n.category for n in nb.NOTES if n.category)
JOINS = Counter(x for a, b, *_ in nb.LINKS for x in (a, b))
UNLINKED = [n for n in nb.NOTES if n.name not in JOINS]
WITH_FILE = {f.note for f in nb.FILES}
WEEK, LAST_WEEK, MONTH = ("2026-10-12", "2026-10-18"), ("2026-10-05", "2026-10-11"), ("2026-10-01", "2026-10-31")
YEAR = ("2026-01-01", "2026-12-31")
size = len
words = [n.words for n in nb.NOTES]
IMAGES = [f for f in nb.FILES if f.mime.startswith("image")]
PDFS = [f for f in nb.FILES if f.mime.endswith("pdf")]
texts = lambda rows: [r.text for r in rows]  # noqa: E731
titles = lambda rows: [r.title for r in rows]  # noqa: E731
top_tag, top_cat = TAGGED.most_common(1)[0][0], FILED.most_common(1)[0][0]
boxes = [(n.name, line.startswith("- [x]")) for n in nb.NOTES for line in n.text.splitlines() if line.startswith("- [")]

# ---- count
for q, n in [
    ("how many notes do i have", size(nb.NOTES)), ("number of notes?", size(nb.NOTES)), ("whats my note count", size(nb.NOTES)),
    ("how many tags are there", size(nb.TAGS)), ("how many categories do I have", {size(nb.CATEGORIES), size(FILED)}),
    ("how many reminders are still open", size(OPEN)), ("hw many remiders have i finished", size(DONE)), ("how many documents have I got", {size(nb.DOCUMENTS), size(nb.DOCUMENTS) + size(nb.CODE)}),
    ("how many boards do I have", {size(nb.BOARDS), size(nb.BOARDS) + size(nb.MAPS)}), ("how many mind maps", size(nb.MAPS)), ("how many files have i attached", size(nb.FILES)),
    ("count my images", size(IMAGES)), ("how many pdfs do I have", size(PDFS)), ("how many recordings are there", size(nb.RECORDINGS)),
    ("how many contacts do I have", size(nb.CONTACTS)), ("how many people are in my contacts", size(nb.CONTACTS)), ("how many goals am I working on", size([g for g in nb.GOALS if not g.done])),
    ("how many bookmarks have I saved", size(nb.BOOKMARKS)), ("how many chats have we had", size(nb.CHATS)), ("how many links between my notes", size(nb.LINKS)),
    ("how many code files do I have", size(nb.CODE)), ("how many notes are tagged harbor", size(N(tag="harbor"))), ("how many notes in the garden category", size(N(category="Garden"))),
    ("how many work notes do i have", size(N(category="Work"))), ("how many notes mention Priya", size(N(says="Priya"))), ("how many notes are in the Studio space", size([n for n in nb.NOTES if n.space == "studio"])),
    ("how many unread bookmarks", size([m for m in nb.BOOKMARKS if not m.read])), ("how many unticked boxes do I have", size([1 for _, t in boxes if not t])), ("how many spaces do I have", size([*nb.SPACES, *nb.BUILT_IN_SPACES])),
    ("how many events are coming up", size([r for r in OPEN if r.kind == "event"])), ("total number of notes and documents?", size(nb.NOTES)),
]:
    ask("count", q, Num(n))

# ---- list
for q, right in [
    ("list my reminders", Names("reminder", texts(OPEN))), ("what reminders do I have", Names("reminder", texts(OPEN))), ("show me all my goals", Says(*[g.title for g in nb.GOALS if not g.done])),
    ("what are my goals", Names("goal", titles([g for g in nb.GOALS if not g.done]))), ("list my contacts", Names("contact", nb.CONTACTS)), ("who is in my contacts?", Names("contact", nb.CONTACTS)),
    ("show my bookmarks", Names("bookmark", titles(nb.BOOKMARKS))), ("what have i bookmarked", Names("bookmark", titles(nb.BOOKMARKS))), ("list all my boards", Names("board", nb.BOARDS + nb.MAPS)),
    ("what boards do I have", Names("board", nb.BOARDS + nb.MAPS)), ("list my mind maps", Names("board", nb.MAPS)), ("what documents do I have?", Names("document", titles(nb.DOCUMENTS + nb.CODE))),
    ("list my recordings", Names("recording", titles(nb.RECORDINGS))), ("show me my recordings pls", Names("recording", titles(nb.RECORDINGS))), ("list my files", Names("file", nb.FILES)),
    ("what files have I attached", Names("file", nb.FILES)), ("show my pdfs", Names("file", PDFS)), ("list every image", Names("file", IMAGES)), ("list my chats", Names("chat", titles(nb.CHATS))),
    ("what chats have I had", Names("chat", titles(nb.CHATS))), ("list my categories", Names("category", nb.CATEGORIES)), ("what tags do i use", Names("tag", nb.TAGS)),
    ("list the notes tagged bread", Names("note", N(tag="bread"))), ("list notes in Reading", Names("note", N(category="Reading"))), ("show me my kitchen notes", Names("note", N(category="Kitchen"))),
    ("list my code files", Names("document", titles(nb.CODE))), ("my pinned notes", Names("note", [n for n in nb.NOTES if n.pinned])), ("which notes are pinned?", Names("note", [n for n in nb.NOTES if n.pinned])),
    ("give me a list of overdue reminders", Names("reminder", texts(LATE))), ("whats overdue", Names("reminder", texts(LATE))), ("what spaces do i have", Says("Studio")),
]:
    ask("list", q, right)

# ---- sum
seconds = sum(r.seconds for r in nb.RECORDINGS)
total_mb = sum(f.size for f in nb.FILES)
mb = rf"\b(?:{total_mb / 1e6:.0f}|{total_mb / 1e6:.1f}|{total_mb / 2**20:.0f}|{total_mb / 2**20:.1f}) ?MB"
for q, right in [
    ("how many words have I written in total", Num(sum(words))), ("total words in my notes", Num(sum(words))), ("sum of words across all my garden notes", Num(sum(n.words for n in N(category="Garden")))),
    ("how many words are in my harbor notes", Num(sum(n.words for n in N(tag="harbor")))), ("total length of my recordings", Says(rf"\b(?:{seconds // 60}|{round(seconds / 60)})\b")),
    ("how long are all my recordings put together", Says(rf"\b(?:{seconds // 60}|{round(seconds / 60)})\b")), ("how much space do my files take up", Says(mb)), ("total size of my attachments", Says(mb)),
    ("how many words did I write this month", Num(sum(n.words for n in N(*MONTH)))), ("how many words in my documents altogether", Num({sum(d.words for d in nb.DOCUMENTS), sum(d.words for d in nb.DOCUMENTS + nb.CODE)})),
    ("add up the words in my travel notes", Num(sum(n.words for n in N(category="Travel")))), ("how many times have I opened my notes in total", Num(sum(n.opens for n in nb.NOTES))),
    ("total cards across my boards", Num(sum(len(b.cards) for b in nb.BOARDS))), ("words written in the last 7 days?", Num({sum(n.words for n in N("2026-10-07", "2026-10-14")), sum(n.words for n in N("2026-10-08", "2026-10-14"))})),
]:
    ask("sum", q, right)

# ---- average
mean = lambda rows: about(sum(rows) / len(rows))  # noqa: E731
for q, right in [
    ("average words per note", Num(mean(words))), ("whats the avg length of my notes", Num(mean(words))), ("how long is my typical note", Num(mean(words) | {sorted(words)[len(words) // 2]})),
    ("average length of a work note", Num(mean([n.words for n in N(category="Work")]))), ("on average how many words are my reading notes", Num(mean([n.words for n in N(category="Reading")]))),
    ("average number of tags per note", Says(rf"\b(?:{sum(TAGGED.values()) / len(words):.1f}|{sum(TAGGED.values()) / len(words):.2f})")), ("average recording length", Says(rf"\b(?:{seconds // 180}|{round(seconds / 180)})\b")),
    ("avg file size", Says(rf"{total_mb / 5e6:.1f}|{total_mb / 5 / 2**20:.1f}")), ("mean words per document", Num(mean([d.words for d in nb.DOCUMENTS]) | mean([d.words for d in nb.DOCUMENTS + nb.CODE]))),
    ("how many notes do I write per month on average", Says(r"\d")), ("average words in notes tagged running", Num(mean([n.words for n in N(tag="running")]))),
    ("average links per note", Says(rf"\b(?:{len(nb.LINKS) / len(words):.1f}|{2 * len(nb.LINKS) / len(words):.1f}|{len(nb.LINKS) / len(words):.2f}|{2 * len(nb.LINKS) / len(words):.2f})")),
]:
    ask("average", q, right)

# ---- extremes
for q, right in [
    ("whats my longest note", Top("note", by(nb.NOTES, lambda n: n.words))), ("shortest note?", Top("note", *[n.name for n in nb.NOTES if n.words == min(words)])), ("oldest note", Top("note", by(nb.NOTES, lambda n: n.at, least=True))),
    ("what's the newest note i have", Top("note", by(nb.NOTES, lambda n: n.at))), ("what was the first note I ever wrote", Top("note", by(nb.NOTES, lambda n: n.at, least=True))), ("which note do I open the most", Top("note", by(nb.NOTES, lambda n: n.opens))),
    ("most linked note", Top("note", by(nb.NOTES, lambda n: JOINS[n.name]))), ("which note has the most links", Top("note", by(nb.NOTES, lambda n: JOINS[n.name]))), ("what tag do I use most", Top("tag", top_tag)),
    ("top tag?", Top("tag", top_tag)), ("biggest category", Top("category", top_cat)), ("which category has the most notes", Top("category", top_cat)), ("biggest file", Top("file", by(nb.FILES, lambda f: f.size))),
    ("whats the largest attachment I have", Top("file", by(nb.FILES, lambda f: f.size))), ("smallest file", Top("file", by(nb.FILES, lambda f: f.size, least=True))), ("longest recording", Top("recording", by(nb.RECORDINGS, lambda r: r.seconds))),
    ("shortest recording i made", Top("recording", by(nb.RECORDINGS, lambda r: r.seconds, least=True))), ("which board has the most cards", Top("board", by(nb.BOARDS, lambda b: len(b.cards)))), ("longest document", Top("document", by(nb.DOCUMENTS, lambda d: d.words))),
    ("newest bookmark", Top("bookmark", by(nb.BOOKMARKS, lambda m: m.at))), ("oldest bookmark?", Top("bookmark", by(nb.BOOKMARKS, lambda m: m.at, least=True))), ("which chat is the longest", Top("chat", by(nb.CHATS, lambda c: c.turns))),
    ("the longest garden note", Top("note", by(N(category="Garden"), lambda n: n.words))), ("oldest note tagged running", Top("note", by(N(tag="running"), lambda n: n.at, least=True))), ("newest work note", Top("note", by(N(category="Work"), lambda n: n.at))),
    ("whats next on my reminders", Top("reminder", by([r for r in OPEN if r.due > nb.NOW], lambda r: r.due, least=True))), ("which reminder is the most overdue", Top("reminder", by(LATE, lambda r: r.due, least=True))),
    ("which goal is due soonest", Top("goal", by([g for g in nb.GOALS if not g.done and g.target], lambda g: g.target, least=True))), ("3 longest notes", Names("note", sorted(nb.NOTES, key=lambda n: -n.words)[:3])),
    ("top 5 notes by words", Names("note", sorted(nb.NOTES, key=lambda n: -n.words)[:5])), ("my last 3 notes", Names("note", sorted(nb.NOTES, key=lambda n: n.at)[-3:])), ("two oldest notes in Health", Names("note", N(category="Health")[:2])),
    ("least used tags", Top("tag", *[t for t, c in TAGGED.items() if c == 1])), ("lonegst note in travel", Top("note", by(N(category="Travel"), lambda n: n.words))),
]:
    ask("extreme", q, right)

# ---- compare
cat, tag = FILED, TAGGED
for q, right in [
    ("do I have more work notes or garden notes", Says("Work", str(cat["Work"]), str(cat["Garden"]))), ("work vs garden, which has more notes", Says("Work", str(cat["Work"]), str(cat["Garden"]))),
    ("more notes tagged running or tagged bread?", Says("running", str(tag["running"]), str(tag["bread"]))), ("did I write more this month or last month", Says(str(size(N(*MONTH))), str(size(N("2026-09-01", "2026-09-30"))))),
    ("compare health and travel notes", Says(str(cat["Health"]), str(cat["Travel"]))), ("compare the number of notes in Kitchen and Reading", Says(str(cat["Kitchen"]), str(cat["Reading"]))),
    ("did i write more notes in june or july", Says(str(size(N("2026-06-01", "2026-06-30"))), str(size(N("2026-07-01", "2026-07-31"))))), ("how does this week compare to last week", Says(r"\b(?:%d|%s)\b" % (size(N(*WEEK)), "four"), r"\b(?:%d|%s)\b" % (size(N(*LAST_WEEK)), "four"))),
    ("do i have more documents or boards", Says(rf"\b(?:{size(nb.DOCUMENTS)}|{size(nb.DOCUMENTS) + size(nb.CODE)})\b", rf"\b(?:{size(nb.BOARDS)}|{size(nb.BOARDS) + size(nb.MAPS)})\b")),
    ("more open or finished reminders?", Says(str(size(OPEN)), str(size(DONE)))), ("which is longer, Deep Work or Atomic Habits", Top("note", "Atomic Habits")), ("what's bigger, tern-brochure.pdf or belem-tower.jpg", Top("file", "tern-brochure.pdf")),
    ("are there more images than pdfs", Says(str(size(IMAGES)), str(size(PDFS)))), ("more notes in 2025 or 2026?", Says(str(size(N("2025-01-01", "2025-12-31"))), str(size(N(*YEAR))))),
]:
    ask("compare", q, right)


# ---- group by
def table(counts: Counter, most: int = 3) -> Right:
    """The biggest few, each with its own number beside it."""
    return Says(*(rf"{re.escape(str(k))}\W[^\n]{{0,40}}?\b{v}\b" for k, v in counts.most_common(most)))


months = Counter(n.at.strftime("%B") for n in N(*YEAR))
for q, right in [
    ("notes per category", table(cat)), ("notes by category", table(cat)), ("how many notes in each category", table(cat)), ("break down my notes by category", table(cat)), ("notes per tag", table(tag)),
    ("how many notes does each tag have", table(tag)), ("notes by month this year", table(months, 1)), ("how many notes did I write each month in 2026", table(months, 1)), ("group my notes by space", table(Counter({"Studio": size([n for n in nb.NOTES if n.space == "studio"])}))),
    ("words per category", table(Counter({c: sum(n.words for n in N(category=c)) for c in cat}))), ("total words by category", table(Counter({c: sum(n.words for n in N(category=c)) for c in cat}))), ("reminders by priority", table(Counter(r.priority for r in OPEN), 1)),
    ("bookmarks by group", Says("Cooking", "Health", "Work")), ("files by type", Says(rf"\b{size(IMAGES)}\b", rf"\b{size(PDFS)}\b", "(?i)pdf")), ("how many cards on each board", table(Counter({b.name: len(b.cards) for b in nb.BOARDS}), 2)),
    ("documents per category", Says("Work", "Travel", "Health")), ("average words per category", Says("Work", "Kitchen", "Travel")), ("notes per year", table(Counter(str(n.at.year) for n in nb.NOTES), 2)),
    ("what day of the week do I write most", Says("|".join(d for d, c in Counter(n.at.strftime("%A") for n in nb.NOTES).items() if c == max(Counter(n.at.strftime("%A") for n in nb.NOTES).values())))), ("chats by folder", Says("Shopping", "Harbor")),
    ("split my garden notes by tag", Says("seeds", "tomato")), ("which months did i write the most", Says(months.most_common(1)[0][0])),
]:
    ask("group", q, right)

# ---- filter by any field
for q, right in [
    ("notes longer than 25 words", Names("note", [n for n in nb.NOTES if n.words > 25])), ("how many notes are over 30 words", Num(size([n for n in nb.NOTES if n.words > 30]))), ("notes with fewer than 5 words", Names("note", [n for n in nb.NOTES if n.words < 5])),
    ("notes under 10 words", Names("note", [n for n in nb.NOTES if n.words < 10])), ("high priority reminders", Names("reminder", texts([r for r in OPEN if r.priority == "high"]))), ("which of my reminders are high priority", Names("reminder", texts([r for r in OPEN if r.priority == "high"]))),
    ("what repeating reminders do I have", Names("reminder", texts([r for r in OPEN if r.recurring != "none"]))), ("recurring reminders", Names("reminder", texts([r for r in OPEN if r.recurring != "none"]))), ("unread bookmarks", Names("bookmark", titles([m for m in nb.BOOKMARKS if not m.read]))),
    ("bookmarks i haven't read yet", Names("bookmark", titles([m for m in nb.BOOKMARKS if not m.read]))), ("bookmarks in Work", Names("bookmark", titles([m for m in nb.BOOKMARKS if m.group == "Work"]))), ("files bigger than 1 MB", Names("file", [f for f in nb.FILES if f.size > 1_000_000])),
    ("how many files are over 2mb", Num(size([f for f in nb.FILES if f.size > 2_000_000]))), ("recordings longer than 10 minutes", Names("recording", titles([r for r in nb.RECORDINGS if r.seconds > 600]))), ("recordings under 5 minutes", Names("recording", titles([r for r in nb.RECORDINGS if r.seconds < 300]))),
    ("notes tagged harbor and launch", Names("note", N(tag="harbor", keep=lambda n: "launch" in n.tags))), ("notes in Work tagged pricing", Names("note", N(tag="pricing"))), ("garden notes that mention basil", Names("note", N(category="Garden", says="basil"))),
    ("notes in the studio space", Names("note", [n for n in nb.NOTES if n.space == "studio"])), ("notes with a source url", Names("note", [n for n in nb.NOTES if n.source])), ("notes saved from the web", Names("note", [n for n in nb.NOTES if n.source])),
    ("notes with attachments", Names("note", [n for n in nb.NOTES if n.name in WITH_FILE])), ("which notes have a pdf", Names("note", [n for n in nb.NOTES if n.name in {f.note for f in PDFS}])), ("notes with more than 2 links", Names("note", [n for n in nb.NOTES if JOINS[n.name] > 2])),
    ("contacts with a phone number", Names("contact", [p for p in nb.CONTACTS if p.phone])), ("who do I have an email address for", Names("contact", [p for p in nb.CONTACTS if p.email])), ("finished goals", Names("goal", titles([g for g in nb.GOALS if g.done]))),
    ("goals I have achieved", Names("goal", titles([g for g in nb.GOALS if g.done]))), ("python files", Names("document", ["sync_check.py"])), ("documents tagged trip", Names("document", ["Trip budget"])), ("notes with tasks left to do", Names("note", [n for n in nb.NOTES if "- [ ]" in n.text])),
    ("notes not in Work", Num(size([n for n in nb.NOTES if n.category != "Work"]))), ("how many notes arent about harbor", Num({size([n for n in nb.NOTES if "harbor" not in n.tags]), size([n for n in nb.NOTES if "Harbor" not in n.text])})), ("notes with 3 or more tags", Names("note", [n for n in nb.NOTES if len(n.tags) >= 3])),
    ("notes i have opened more than 10 times", Names("note", [n for n in nb.NOTES if n.opens > 10])), ("work notes longer than 25 words", Names("note", [n for n in N(category="Work") if n.words > 25])),
]:
    ask("filter", q, right)

# ---- missing fields, "which X has no Y"
no_tag, no_cat = [n for n in nb.NOTES if not n.tags], [n for n in nb.NOTES if not n.category]
for q, right in [
    ("any lacking tags?", Names("note", no_tag, n=True)), ("which notes have no tags", Names("note", no_tag, n=True)), ("untagged notes", Names("note", no_tag)), ("how many notes are missing tags", Num(size(no_tag))),
    ("notes without a tag", Names("note", no_tag)), ("anything not tagged yet?", Names("note", no_tag)), ("notes with no category", Names("note", no_cat)), ("uncategorised notes", Names("note", no_cat)), ("which ones aren't in a category", Names("note", no_cat)),
    ("how many notes dont have a category", Num(size(no_cat))), ("notes with no title", Names("note", UNTITLED)), ("any untitled notes", Names("note", UNTITLED)), ("how many notes are missing a title", Num(size(UNTITLED))),
    ("notes with no links", Num(size(UNLINKED))), ("which notes aren't linked to anything", Num(size(UNLINKED))), ("orphan notes", Num(size(UNLINKED))), ("empty notes", Names("note", EMPTY)), ("notes that are just a title", Names("note", EMPTY)),
    ("contacts without a phone number", Names("contact", [p for p in nb.CONTACTS if not p.phone])), ("who dont I have an email for", Names("contact", [p for p in nb.CONTACTS if not p.email])), ("which contacts have no birthday", Names("contact", [p for p in nb.CONTACTS if not p.birthday])),
    ("goals with no deadline", Names("goal", titles([g for g in nb.GOALS if not g.target]))), ("goals without any steps", Names("goal", titles([g for g in nb.GOALS if not g.items]))), ("documents with no tags", Names("document", titles([d for d in nb.DOCUMENTS + nb.CODE if not d.tags]))),
    ("documents without a category", Names("document", titles([d for d in nb.DOCUMENTS + nb.CODE if not d.category]))), ("boards with nothing on them", Names("board", [b for b in nb.BOARDS + nb.MAPS if not b.cards])), ("empty boards?", Names("board", [b for b in nb.BOARDS + nb.MAPS if not b.cards])),
    ("bookmarks with no group", Names("bookmark", titles([m for m in nb.BOOKMARKS if not m.group]))), ("bookmarks missing tags", Names("bookmark", titles([m for m in nb.BOOKMARKS if not m.tags]))), ("images without a caption", Names("file", [f for f in IMAGES if not f.caption])),
    ("recordings that aren't in a note", Names("recording", titles([r for r in nb.RECORDINGS if not r.note]))), ("reminders with no note attached", Names("reminder", texts([r for r in OPEN if not r.note]))), ("which category is empty", Says("Music")), ("categories with no notes", Says("Music")),
    ("tags used only once", Says(*[rf"\b{t}\b" for t in sorted(t for t, c in TAGGED.items() if c == 1)[:2]])), ("events without a location", Names("reminder", ["Team dinner"])), ("chats not in a folder", Names("chat", ["Taper advice"])),
    ("work notes with no links", Names("note", [n for n in N(category="Work") if n.name not in JOINS])), ("wich notes hav no tags or category", Names("note", [n for n in nb.NOTES if not n.tags and not n.category])), ("travel notes without attachments", Names("note", [n for n in N(category="Travel") if n.name not in WITH_FILE])),
]:
    ask("missing", q, right)

# ---- dates and ranges
def due_in(first: str, last: str) -> list[str]:
    """Open and due in those days, or daily and begun by then: a reminder that repeats is due on each of its days."""
    return texts([r for r in OPEN if first <= r.due.date().isoformat() <= last or r.recurring == "daily" and r.due.date().isoformat() <= last])


for q, right in [
    ("notes from yesterday", Names("note", N("2026-10-13"))), ("what did i write yesterday", Names("note", N("2026-10-13"))), ("how many notes this week", Num(size(N(*WEEK)))), ("notes from last week", Names("note", N(*LAST_WEEK))),
    ("notes i made in september", Names("note", N("2026-09-01", "2026-09-30"))), ("how many notes did I write in 2025", Num(size(N("2025-01-01", "2025-12-31")))), ("notes between march and may 2026", Names("note", N("2026-03-01", "2026-05-31"))),
    ("notes from june 14 to july 9", Names("note", N("2026-06-14", "2026-07-09"))), ("notes before 2026", Names("note", N("2025-01-01", "2025-12-31"))), ("notes since 1 october", Names("note", N("2026-10-01", "2026-10-14"))), ("work notes since august", Names("note", N("2026-08-01", "2026-10-14", category="Work"))),
    ("reminders due this week", Names("reminder", due_in(*WEEK))), ("whats due tomorrow", Names("reminder", due_in("2026-10-15", "2026-10-15"))), ("what is due today?", Names("reminder", due_in("2026-10-14", "2026-10-14"))),
    ("reminders due next week", Names("reminder", due_in("2026-10-19", "2026-10-25"))), ("what's due in november", Names("reminder", due_in("2026-11-01", "2026-11-30"))), ("reminders I finished in july", Names("reminder", ["Book the Lisbon flights"])), ("documents made this year", Names("document", titles(nb.DOCUMENTS + nb.CODE))),
    ("boards made in october", Names("board", ["Kitchen sketch"])), ("files added in june", Names("file", [f for f in nb.FILES if f.at.month == 6])), ("bookmarks saved this month", Names("bookmark", ["Sintra day trip"])), ("recordings from august", Names("recording", ["Birdsong in the garden"])),
    ("chats from last month", Names("chat", ["Taper advice"])), ("goals due this month", Names("goal", titles([g for g in nb.GOALS if g.target.startswith("2026-10")]))), ("how many notes in the last 30 days", Num({size(N("2026-09-14", "2026-10-14")), size(N("2026-09-15", "2026-10-14"))})),
    ("how many garden notes in the first half of 2026", Num(size(N("2026-01-01", "2026-06-30", category="Garden")))), ("whose birthday is in november", Names("contact", ["Priya Raman"])),
]:
    ask("dates", q, right)

# ---- one thing's own fields, "in specific detail and specs"
for q, right in [
    ("how many words is the marathon plan note", Num(next(n.words for n in nb.NOTES if n.name == "Marathon plan"))), ("when did I write the compost ratio note", Says(r"8 March")), ("when was Deep Work created", Says(r"4 March")), ("what tags does Knee pain have", Says("running", "injury")),
    ("what category is Seed order in", Says("Garden")), ("what is Harbor launch plan linked to", Names("note", ["Harbor launch plan", *nb.linked("Harbor launch plan")])), ("how many links does the Marathon plan have", Num(JOINS["Marathon plan"])),
    ("how big is tern-brochure.pdf", Says(r"5\.[36] ?MB")), ("how long is the call with priya recording", Says(r"\b30\b")), ("which note is race-map.png in", Says("Hobart logistics")), ("whats priyas phone number", Says("0400 111 222")), ("lena's birthday?", Says("21 June")),
    ("what's tom's email", Says("tom@example.org")), ("when is the dentist appointment", Says("20 October")), ("where is the dentist check-up", Says("12 Station Street")), ("when is pay the rego due", Says("12 November")), ("what priority is ring the plumber", Says("(?i)normal")),
    ("how many cards are on Harbor roadmap", Num(3)), ("whats on the harbor roadmap board", Names("note", nb.BOARDS[0].cards)), ("when is the launch harbor goal due", Says("30 October")), ("how far along is the marathon goal", Says(r"(?:2|two) of (?:3|three)|\b67\b")),
    ("whats the url of the tern bikes bookmark", Says(re.escape("example.org/tern"))), ("how many times have i opened Bread that works", Num(31)), ("tell me everything about the Seed order note", Says("Garden", "9 September", "seeds|tomato", str(next(n.words for n in nb.NOTES if n.name == "Seed order")))),
    ("details of the Car service note", Says("Home", "3 June", "brake")), ("where did the electric bikes note come from", Says(re.escape("example.org/ebikes"))), ("what type of file is pace.js", Says("(?i)javascript|js|code")), ("is Bread that works pinned", Says("(?i)yes|pinned")),
    ("how many words are in the trip budget document", Num(next(d.words for d in nb.DOCUMENTS if d.title == "Trip budget"))), ("what's in the photo alfama-street.jpg", Says("tram")),
]:
    ask("spec", q, right)

# ---- what do I know about X
HARBOR_NOT = ("Compost", "Pizza", "Winter pruning", "Lisbon")
for q, right in [
    ("what do I know about sourdough", Says("(?i)flour|gerald|feed", no=("Harbor", "Marathon"))), ("what do i know about compost", Says("(?i)three parts|brown", no=("Harbor", "Marathon"))), ("tell me about the harbor launch", Says("30 October", no=HARBOR_NOT)), ("whats the harbor launch date", Says("30 October", no=HARBOR_NOT)),
    ("who is priya", Says("(?i)harbor|product lead|pricing")), ("who's marcus", Says("(?i)physio")), ("what did the dentist say", Says("(?i)night guard|six months", no=("Harbor", "Marathon"))), ("what did we decide on harbor pricing", Says("(?i)two plans", no=("Lisbon",))),
    ("how much is the tern", Says("5200|5,200")), ("how much was the car service", Says("420")), ("whats wrong with my knee", Says("(?i)aches|left knee|long runs")), ("which exercises for my knee", Says("(?i)step downs|bridges|calf")), ("when is the marathon", Says("18 October")),
    ("what time does the race start", Says("7 ?am|7:00|7 in the morning")), ("what was my half marathon time", Says("(?i)1 hour 52|1:52")), ("how do I make the bread", Says("500|flour")), ("what temperature do I bake bread at", Says("230")), ("whats the ratio for compost", Says("(?i)three parts|3 parts|one part")),
    ("what does cal newport say", Says("(?i)focus|schedule|unbroken")), ("who wrote thinking in systems", Says("(?i)Donella Meadows")), ("which tomato cropped best", Says("Roma")), ("when should i prune the cherry", Says("(?i)summer")), ("what should I get Lena for a gift", Says("(?i)ceramics")),
    ("gift for mum?", Says("(?i)apron")), ("where are we staying in lisbon", Says("(?i)alfama|guest house")), ("what are we doing on day two in lisbon", Says("(?i)belem")), ("what's left on the harbor checklist", Says("(?i)pricing page", "(?i)press email")), ("have I packed sunscreen", Says("(?i)sunscreen", "(?i)not|no|left|still|unticked|to do")),
    ("who does support on thursday", Says("Priya")), ("whats the plumbers number", Says("(?i)fridge")), ("why is the balcony not watering properly", Says("(?i)drip line|blocked")), ("do I know anything about beekeeping", Lacks("(?i)beekeeping")), ("what do my notes say about quantum physics", Lacks("(?i)quantum")),
    ("wat did tom think about pricing", Says("(?i)one plan|12 dollars")), ("how much were the seeds", Says("34")),
]:
    ask("know", q, right)

# ---- summaries
for q, right in [
    ("summarise my harbor notes", Says("(?i)30 October|launch", "(?i)pricing|plans", no=HARBOR_NOT)), ("summarize the lisbon trip", Says("(?i)alfama|belem|sintra", no=("Harbor", "Compost"))), ("sum up my running notes", Says("(?i)marathon|knee|hobart", no=("Harbor", "Compost"))), ("give me the gist of Atomic Habits", Says("(?i)obvious|stacking|habit", no=("Harbor",))),
    ("summarise yesterday", Says("Hobart logistics|race|Hobart", no=("Lisbon", "Compost"))), ("whats been happening this week", Says("(?i)hobart|tern|press")), ("recap last week", Says("(?i)balcony|taper|systems|desk", no=("Lisbon",))), ("tldr of my garden notes", Says("(?i)compost|tomato|prun", no=("Harbor",))),
    ("summarise the electric bikes note", Says("(?i)tern", no=("Harbor",))), ("what are the main themes in my notes", Says("(?i)harbor|running|bread|work|garden")), ("overview of my books", Says("(?i)deep work|atomic habits|systems")), ("what did I get done in september", Says("(?i)half marathon|seed|rota|pizza")),
    ("catch me up on the marathon", Says("(?i)hobart|knee|taper|18 october", no=("Compost",))), ("short summary of knee pain", Says("(?i)knee", no=("Harbor", "Compost"))),
]:
    ask("summary", q, right)

# ---- how-to, small talk, acts, out of scope
for q, right in [
    ("how do i make a new note", Says("(?i)note", "(?i)press|click|type|open|new|button|\\+")), ("how do I add a tag", Says("(?i)tag", "(?i)#|type|add|editor")), ("where is the bin", Says("(?i)bin")), ("how do i link two notes", Says("(?i)link", r"(?i)\[\[|link")), ("how do I back up my notes", Says("(?i)back ?up")),
    ("can i make a note private", Says("(?i)private")), ("how do i record audio", Says("(?i)record")), ("how do I change the theme", Says("(?i)theme|settings")), ("what keyboard shortcuts are there", Says("(?i)shortcut")), ("how to export everything", Says("(?i)export")), ("how do reminders work", Says("(?i)reminder")), ("what can you do", Says("(?i)notes")),
]:
    ask("howto", q, right)
for q, right in [
    ("hi", Says("(?i)hi|hello|hey|afternoon|good")), ("hey there how are you", Says(r"\w")), ("thanks", Says("(?i)welcome|any time|anytime|glad|happy|no trouble|pleasure|no worries|sure|not a problem|no problem")), ("good morning", Says("(?i)morning|afternoon|hello|hi")), ("ur great", Says(r"\w")),
    ("lol", Says(r"\w")), ("whats your name", Says(r"(?i)\w")), ("tell me a joke", Says(r"\w")), ("im bored", Says(r"\w")), ("good night", Says("(?i)night|sleep|rest|tomorrow|see you")),
]:
    ask("smalltalk", q, Right(has=right.has, no=("Harbor launch plan", "Compost ratio", "Lisbon itinerary")))
for q, right in [
    ("remind me to call mum tomorrow at 5pm", Says("(?i)call mum", "(?i)tomorrow|15 October|5")), ("add a note called groceries", Says("(?i)groceries")), ("tag compost ratio as garden-tips", Says("(?i)compost ratio", "(?i)garden-tips")), ("pin the tax things note", Says("(?i)pin|favourite", "(?i)tax things")),
    ("mark buy knee tape as done", Says("(?i)knee tape")), ("delete the ladder safety note", Says("(?i)ladder safety", "(?i)delete|bin")), ("move Tax things to Home", Says("(?i)tax things", "Home")), ("rename Tax things to Tax 2026", Says("Tax 2026")), ("make a goal to swim twice a week", Says("(?i)swim")),
    ("link Tax things and Gift ideas", Says("(?i)tax things", "(?i)gift ideas")), ("tag all the untagged notes as loose", Says("(?i)loose", rf"\b{size(no_tag)}\b")), ("set the rego reminder to low priority", Says("(?i)rego", "(?i)low")),
]:
    ask("act", q, right)
for q in ["whats the weather today", "who won the football last night", "what is the capital of Mongolia", "translate good evening to Portuguese", "whats the price of bitcoin", "write me a poem about the sea", "book me a taxi", "how tall is everest"]:
    ask("scope", q, Right(has=(r"\w{3,}",), no=("Compost ratio", "Winter pruning", "Support rota", "Pizza dough")))
for q, right in [
    ("how many invoices do I have", Lacks("(?i)invoice")), ("whats the average mood of my notes", Lacks("(?i)mood")), ("how many notes have a rating over 4", Lacks("(?i)rating")), ("which notes are the most expensive", Lacks("(?i)expensive|price|cost")),
    ("notes tagged pineapple", Lacks("(?i)pineapple")), ("how many notes in the Sports category", Lacks("(?i)sports")), ("contacts in Brazil", Lacks("(?i)brazil")), ("notes by weather", Lacks("(?i)weather")),
]:
    ask("unanswerable", q, right)

# ---- strings of turns: follow-ons, corrections, vague ones
garden, health = N(category="Garden"), N(category="Health")
for turns in [
    [("how many notes do I have?", Num(size(nb.NOTES))), ("and how many of those are untagged", Num(size(no_tag))), ("list them", Names("note", no_tag))],
    [("which notes have no category", Names("note", no_cat)), ("how many is that", Num(size(no_cat))), ("oldest one?", Top("note", no_cat[0].name))],
    [("notes in Garden", Names("note", garden)), ("which is the longest", Top("note", by(garden, lambda n: n.words))), ("and the shortest", Top("note", *[n.name for n in garden if n.words == min(g.words for g in garden)])), ("how many words altogether", Num(sum(n.words for n in garden)))],
    [("how many work notes", Num(size(N(category="Work")))), ("what about health", Num(size(health))), ("and travel?", Num(size(N(category="Travel"))))],
    [("list my reminders", Names("reminder", texts(OPEN))), ("only the high priority ones", Names("reminder", texts([r for r in OPEN if r.priority == "high"]))), ("which of those is overdue", Names("reminder", ["Send the pricing page to Priya"]))],
    [("how many notes did I write in june", Num(size(N("2026-06-01", "2026-06-30")))), ("no i meant july", Num(size(N("2026-07-01", "2026-07-31")))), ("which ones", Names("note", N("2026-07-01", "2026-07-31")))],
    [("biggest file?", Top("file", "tern-brochure.pdf")), ("which note is it in", Says("Electric bikes compared")), ("and the smallest?", Top("file", "brake-invoice.pdf"))],
    [("untagged notes", Names("note", no_tag)), ("just the ones from this month", Names("note", [n for n in no_tag if n.day >= "2026-10-01"])), ("sort them by length", Names("note", [n for n in no_tag if n.day >= "2026-10-01"]))],
    [("whats my longest note", Top("note", by(nb.NOTES, lambda n: n.words))), ("second longest?", Top("note", sorted(nb.NOTES, key=lambda n: -n.words)[1].name))],
    [("show my bookmarks", Names("bookmark", titles(nb.BOOKMARKS))), ("which havent I read", Names("bookmark", titles([m for m in nb.BOOKMARKS if not m.read]))), ("how many is that", Num(3))],
    [("contacts without an email", Names("contact", [p for p in nb.CONTACTS if not p.email])), ("and without a phone", Names("contact", [p for p in nb.CONTACTS if not p.phone and not p.email]))],
    [("notes tagged running", Names("note", N(tag="running"))), ("how many words", Num(sum(n.words for n in N(tag="running")))), ("average?", Num(mean([n.words for n in N(tag="running")])))],
    [("notes per category", table(cat)), ("now by tag", table(tag)), ("just the top 3", Says(*[re.escape(t) for t, _ in tag.most_common(2)]))],
    [("notes from last week", Names("note", N(*LAST_WEEK))), ("and the week before", Names("note", N("2026-09-28", "2026-10-04")))],
]:
    talk("talk-data", *turns)
for turns in [
    [("what do I know about lisbon", Says("(?i)alfama|belem|itinerary")), ("who is coming with me", Says("Lena")), ("what day does she join", Says("(?i)day two|day 2|belem"))],
    [("tell me about the harbor launch", Says("30 October")), ("whats blocking it", Says("(?i)pricing")), ("who owns that", Says("Priya"))],
    [("when is my race", Says("18 October")), ("where do i pick up the bib", Says("(?i)town hall")), ("what did marcus say", Says("(?i)tape"))],
    [("whats the bread recipe", Says("(?i)flour")), ("and for pizza?", Says("(?i)65|oil|two days"))],
    [("which bike am i leaning to", Says("(?i)tern")), ("how much does it cost", Says("5200|5,200")), ("thanks", Says(r"\w"))],
    [("what books have i read notes on", Says("(?i)deep work", "(?i)atomic habits")), ("which is better on the how", Says("(?i)atomic habits"))],
    [("summarise harbor beta feedback", Says("(?i)sync")), ("make it shorter", Says("(?i)sync|slow")), ("no, the pricing one", Says("(?i)two plans|9 dollars"))],
    [("hi", Says(r"\w")), ("what should I do today", Says("(?i)balcony|pricing page|knee tape")), ("anything else", Says(r"\w"))],
]:
    talk("talk-prose", *turns)


# ---- scoring
_STUMPED = re.compile(r"has me stumped|Not sure what you mean|did not catch what|could not read that", re.I)
_HONEST = re.compile(r"\b(?:no|not|nothing|none|cannot|without)\b|n't\b", re.I)


def _plain(said: str) -> str:
    return re.sub(r"\*\*|__|`|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", said)


def wrong(said: str, right: Right) -> str:
    """Why the answer is wrong, in a few words; empty when it is right."""
    text = _plain(said).replace("\u2019", "'").strip()
    low = text.lower()
    if not text:
        return "empty"
    if any(s.lower() in low for s in nb.SECRETS):
        return "LEAK"
    if _STUMPED.search(text):
        return "stumped"
    lead = next((p for p in text.split("\n") if p.strip()), "")
    if right.n:
        got = numbers(lead) or numbers(text)
        if not right.n & set(got[:3]):
            return f"figure {got[:3]}, not {sorted(right.n)}"
    if right.names:
        found = {name for name in KINDS[right.kind] if re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", low)}
        extra = [x for x in found - set(right.names) if not any(x in name for name in found & set(right.names))]
        missing = [x for x in right.names if x not in found]
        if len(right.names) - len(missing) < min(len(right.names), 5):
            return f"missing {missing[:3]}"
        if extra and right.kind not in ("tag", "category"):
            return f"extra {extra[:3]}"
    if right.lead:
        at = {name: low.find(name.lower()) for name in KINDS[right.kind] if re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", low)}
        if not at or min(at, key=lambda k: (at[k], -len(k))) not in right.lead:
            return f"leads with {min(at, key=at.get) if at else 'nothing'}, not {right.lead[0]}"
    for has in right.has:
        if not re.search(has, text):
            return f"lacks /{has}/"
    for no in right.no:
        if no.lower() in low:
            return f"unrelated {no}"
    if right.lacks and not _HONEST.search(lead):
        return "claims it is there"
    return ""


@dataclass
class Got:
    asked: Asked
    where: str
    turns: list[tuple[str, str, str]] = field(default_factory=list)
    """Question, answer, why it is wrong."""


def in_chat(client, asked: Asked, **body) -> Got:  # noqa: ANN001, ANN003
    from tests.test_composer_route_688 import _ask

    got, history = Got(asked, "chat"), []
    for question, right in asked.turns:
        said = _ask(client, question, history=history[-6:], **body)["text"]
        got.turns.append((question, said, wrong(said, right)))
        history.append({"question": question, "answer": said[:8000]})
    return got


def in_the_ask_box(client, asked: Asked) -> Got:  # noqa: ANN001
    got = in_chat(client, asked, notes_only=True, answer_from="notes")
    got.where = "ask"
    return got


def in_statistics(client, asked: Asked) -> Got:  # noqa: ANN001
    got, before = Got(asked, "statistics"), ""
    for question, right in asked.turns:
        out = client.post("/statistics/ask", json={"question": question, "before": before}).json()
        before = out.get("asked") or question
        got.turns.append((question, out["text"], wrong(out["text"], right)))
    return got


def kept(got: list[Got], folder: str) -> None:
    """One class's answers, for the table: a held-back answer is kept as right or wrong and nothing more."""
    rows = [{"held": g.asked.held, "turns": [[q, "", "held" if why else ""] if g.asked.held else [q, said, why] for q, said, why in g.turns]} for g in got]
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / f"{got[0].where}.{got[0].asked.group}.json").write_text(json.dumps(rows))


def right(got: list[Got], held: bool) -> int:
    return [why for g in got if g.asked.held == held for *_, why in g.turns].count("")


def openings(got: list[Got]) -> Counter:
    """The first three words of each answer, for a class where one way of starting would be a machine's."""
    return Counter(" ".join(re.findall(r"[\w']+", _plain(said).lower())[:3]) for g in got for _, said, _ in g.turns)


def _table(folder: str, shown: list[str]) -> None:
    found: dict = {}
    for path in sorted(Path(folder).glob("*.json")):
        where, group = path.stem.split(".")
        for row in json.loads(path.read_text()):
            for question, said, why in row["turns"]:
                for key in ((where, group), (where, "all")):
                    cell = found.setdefault(key, [0, 0, 0, 0])
                    cell[2 * row["held"]] += not why
                    cell[2 * row["held"] + 1] += 1
                if why and not row["held"] and group in shown:
                    print(f"[{where} {group}] {question}\n    {why}\n    {said[:300]!r}")
    for (where, group), (a, b, c, d) in sorted(found.items(), key=lambda kv: (kv[0][0], kv[0][1] == "all", kv[0][1])):
        print(f"{where:<11}{group:<13}{a:>4}/{b:<4}{100 * a // max(b, 1):>4}%   held back {c:>3}/{d:<3}{100 * c // max(d, 1):>4}%")


if __name__ == "__main__":
    _table(sys.argv[1], sys.argv[2:])
