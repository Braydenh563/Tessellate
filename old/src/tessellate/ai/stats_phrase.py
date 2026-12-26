"""The words of a counted answer (`stats_say.py`): a figure said with its noun, what it is kept to and its days, and a
question said in full so it reads back as itself."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import stats_book, stats_period
from tessellate.ai.stats_book import THINGS, Book, Item, Narrow, Thing
from tessellate.ai.stats_group import Bar
from tessellate.ai.stats_period import Period
from tessellate.ai.stats_read import Ask
from tessellate.ai.stats_words import DAY_PARTS
from tessellate.core.database import UNCATEGORISED
from tessellate.core.listing import listed


@dataclass
class Desk:
    """What every answer needs in hand."""

    book: Book
    session: Session
    now: datetime
    first_day: int
    #: The page asks for the same notes in the same days dozens of times over, for one count or another.
    _held: dict[tuple, list[Item]] = field(default_factory=dict, repr=False)

    @property
    def today(self) -> date:
        return self.now.date()

    def items(self, key: str, period: Period | None, narrow: Narrow = Narrow()) -> list[Item]:
        """The items of one count. The list is shared by all who ask: read it, never change it."""
        asked = (key, period, narrow)
        if asked not in self._held:
            self._held[asked] = stats_book.items(self.book, self.session, key, period, narrow)
        return self._held[asked]

    def count(self, key: str, period: Period | None, narrow: Narrow = Narrow()) -> int:
        return stats_book.value(THINGS[key], self.items(key, period, narrow))

    def when(self, period: Period | None) -> str:
        said = stats_period.words(period, self.today, self.first_day) if period else ""
        return f" {said}" if said else ""


# --- the words -------------------------------------------------------------------

_DAYS = ("Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays")


def amount(thing: Thing, n: int) -> str:
    if thing.measure == "bytes":
        return size(n)
    return f"{n:,} {thing.noun(n)}" if n else f"no {thing.many}"


def size(n: int) -> str:
    """Bytes as the Library says them."""
    for unit, step in (("GB", 1_000_000_000), ("MB", 1_000_000), ("KB", 1000)):
        if n >= step:
            return f"{n / step:.1f}".removesuffix(".0") + f" {unit}"
    return f"{n} bytes" if n else "no space"


def hours_said(hours: tuple[int, ...]) -> str:
    part = next((name for name, held in DAY_PARTS.items() if held == hours), "")
    if part:
        return "at night" if part == "night" else f"in the {part}"
    if len(hours) == 1:
        return f"between {hours[0]:02}:00 and {(hours[0] + 1) % 24:02}:00"
    return f"before {hours[-1] + 1:02}:00" if hours[0] == 0 else f"after {hours[0]:02}:00"


def days_said(days: tuple[int, ...]) -> str:
    if days in ((5, 6), (0, 1, 2, 3, 4)):
        return "on weekends" if len(days) == 2 else "on weekdays"
    names = [_DAYS[day] for day in days]
    return "on " + listed(names)


def kept_to(narrow: Narrow, one: Thing, n: int = 2) -> str:
    """" in Work tagged idea on weekends": what a count is kept to, after its noun."""
    out = ""
    if narrow.category:
        out += " with no category" if narrow.category == UNCATEGORISED else f" in {narrow.category}"
    said = [f"tagged {narrow.tag}"] if narrow.tag else []
    if narrow.name:
        said.append(f"that name{'s' if n == 1 and one.many == 'notes' else ''} {narrow.name}")
    if narrow.word:
        said.append(f"that mention{'s' if n == 1 and one.many == 'notes' else ''} {narrow.word}")
    if narrow.filed:
        said.append(f"titled or tagged {narrow.filed}")
    if said:
        out += f"{_where(one)} {' '.join(said)}"
    if narrow.weekdays:
        out += f" {days_said(narrow.weekdays)}"
    if narrow.hours:
        out += f" {hours_said(narrow.hours)}"
    return out


def _where(one: Thing) -> str:
    """What says or wears the word: the notes themselves, or the notes a thing is in or on."""
    if one.many.startswith("note") or "{in} hold" in one.held and one.measure == "words":
        return ""
    return " in notes" if one.noted else " on notes"


def sentence(desk: Desk, key: str, period: Period | None, narrow: Narrow, n: int) -> str:
    """The count in a sentence with no full stop: "You wrote 6 notes in Garden in June 2026"."""
    thing = THINGS[key]
    when = desk.when(period)
    form = thing.said if when or narrow.of_time and thing.said.startswith("You wrote") else thing.held
    if key == "notes" and not when and narrow.word and narrow == Narrow(word=narrow.word):
        return f"None of your notes mention {narrow.word}" if not n else f"{amount(thing, n).capitalize()} mention{'s' if n == 1 else ''} {narrow.word}"
    inside = _words_kept_to(narrow, thing, form) if thing.measure == "words" else kept_to(narrow, thing, n)
    if period and period.grain == "day" and narrow.hours:  # "yesterday in the morning"
        inside, when = inside.replace(f" {hours_said(narrow.hours)}", ""), f"{when} {hours_said(narrow.hours)}"
    return filled(form, amount(thing, n), inside, when)


def _words_kept_to(narrow: Narrow, thing: Thing, form: str) -> str:
    """Words are written in a category and in notes that say something: "in notes tagged idea in Work"."""
    if form == thing.held:
        return kept_to(narrow, replace(thing, many="notes"))
    if not (narrow.tag or narrow.name or narrow.word or narrow.filed):
        return kept_to(narrow, thing)
    of_note, rest = replace(narrow, category="", weekdays=(), hours=()), replace(narrow, tag="", name="", word="", filed="")
    return f" in notes{kept_to(of_note, THINGS['notes'])}{kept_to(rest, thing)}"


def filled(form: str, n: str, inside: str, when: str) -> str:
    """A thing's sentence with its count, what it is kept to and its days in their places, the days last by default."""
    return (form if "{when}" in form else form + "{when}").replace("{n}", n).replace("{in}", inside).replace("{when}", when)


def opens(key: str, period: Period | None, narrow: Narrow = Narrow()) -> dict:
    """The address of the items a figure counts, as `GET /statistics/items` takes it."""
    out: dict[str, str] = {"thing": key}
    if period and period.grain != stats_period.ALL:
        out.update({"from": period.first.isoformat()} if period.first else {}, to=period.last.isoformat())
    out.update({name: said for name in ("category", "tag", "name", "word", "filed") if (said := getattr(narrow, name))})
    out.update({name: ",".join(map(str, held)) for name in ("weekdays", "hours") if (held := getattr(narrow, name))})
    return out


def rows(key: str, bars: list[Bar], by: str) -> list[dict]:
    """A chart's rows: each bar with what it opens. A day, a week and a month go as their date, which the page writes in
    the reader's own form."""
    dated = {"day": "%Y-%m-%d", "week": "%Y-%m-%d", "month": "%Y-%m"}.get(by)
    return [{"label": bar.period.first.strftime(dated) if dated else bar.label, "value": bar.value, "opens": opens(key, bar.period, bar.narrow)} for bar in bars]


# --- the question, said in full ----------------------------------------------------

_ASKED = {
    "notes": ("how many notes", "did I write", "do I have"), "words": ("how many words", "did I write", "have I written"),
    "days": ("how many days", "did I write on", "have I written on"),
    "edited": ("how many notes", "did I edit", "have I edited"), "words_added": ("how many words", "did I add to older notes", "did I add to older notes"),
    "opened": ("how many notes", "did I open", "have I opened"), "used": ("how many notes", "did I consult", "have I consulted"),
    "loose": ("how many notes with no link and no tag", "did I write", "do I have"), "to_check": ("how many notes with a filing to check", "did I write", "do I have"),
    "cards": ("how many review cards", "do I have", "do I have"), "cards_due": ("how many review cards waiting", "do I have", "do I have"),
    "links": ("how many links", "did I make", "do I have"), "linked": ("how many linked notes", "did I write", "do I have"),
    "unlinked": ("how many notes with no link", "did I write", "do I have"), "untagged": ("how many notes with no tag", "did I write", "do I have"),
    **{key: (f"how many notes with {one}", "did I write", "do I have") for key, one in stats_book.HOLDING.items()},
    "tagged": ("how many notes with a tag", "did I write", "do I have"),
    "tags": ("how many tags", "did I use", "do I use"), "categories": ("how many categories", "did I use", "do I use"),
    "people": ("how many people", "did I mention", "did I mention"), "places": ("how many places", "did I mention", "did I mention"),
    "tasks_open": ("how many open tasks", "did I write", "do I have"), "tasks_done": ("how many ticked tasks", "did I write", "do I have"),
    "reminders": ("how many reminders", "did I make", "did I make"), "reminders_done": ("how many reminders", "did I finish", "have I finished"),
    "reminders_on_time": ("how many reminders", "did I finish on time", "have I finished on time"),
    "reminders_late": ("how many reminders", "did I finish late", "have I finished late"),
    "reminders_open": ("how many open reminders", "do I have", "do I have"), "reminders_overdue": ("how many overdue reminders", "do I have", "do I have"),
    "reminders_waiting": ("how many reminders", "are due", "are due"),
    "reminders_due": ("how many reminders", "were due", "were due"),
    "goals": ("how many goals", "did I set", "do I have"), "goals_done": ("how many goals", "did I finish", "have I finished"),
    "goals_open": ("how many open goals", "did I set", "do I have"), "steps_done": ("how many goal steps", "did I finish", "have I finished"),
    "promises": ("how many promises", "did I make", "do I have"), "promises_open": ("how many open promises", "did I make", "do I have"),
    "promises_kept": ("how many promises", "did I keep", "have I kept"),
    "documents": ("how many documents", "did I make", "do I have"), "code": ("how many code files", "did I make", "do I have"),
    "boards": ("how many whiteboards", "did I make", "do I have"), "maps": ("how many mind maps", "did I make", "do I have"),
    "pictures": ("how many pictures", "did I add", "do I have"), "files": ("how many files", "did I add", "do I have"),
    "recordings": ("how many recordings", "did I make", "do I have"), "minutes": ("how many minutes of recordings", "did I make", "do I have"),
    "storage": ("how much space", "did I use", "do I use"), "chats": ("how many chats", "did I start", "do I have"),
}
#: A thing as the noun a grouping or a comparison is of ("Finished reminders by month"), where `bare` alone is not it.
_NOUN = {
    "edited": "edited notes", "opened": "opened notes", "used": "consulted notes", "linked": "notes with a link", "words_added": "words added to older notes", "people": "people mentioned", "places": "places mentioned",
    "reminders_done": "finished reminders", "reminders_on_time": "reminders finished on time", "reminders_late": "reminders finished late",
    "reminders": "reminders made", "reminders_due": "reminders due", "reminders_waiting": "reminders due", "goals_done": "finished goals", "steps_done": "finished goal steps",
    "promises_kept": "promises kept", "days": "days written on",
}
#: "What share of my reminders are overdue".
_SHARED = {"reminders_open": "reminders are open", "reminders_overdue": "reminders are overdue", "tasks_open": "tasks are open", "goals_open": "goals are open", "promises_open": "promises are open"}
UNIT_SAID = {"weekday": "day of the week", "hour": "time of day"}


def _narrow_asked(narrow: Narrow) -> str:
    """What a question is kept to, in words the reader reads back."""
    out = ""
    if narrow.category:
        out += " with no category" if narrow.category == UNCATEGORISED else f" in the category {narrow.category}"
    out += f" tagged {narrow.tag}" if narrow.tag else ""
    said = narrow.word or narrow.name
    out += f" that mention {said}" if said else ""
    out += f" titled or tagged {narrow.filed}" if narrow.filed else ""
    out += f" {days_said(narrow.weekdays)}" if narrow.weekdays else ""
    return out + (f" {hours_said(narrow.hours)}" if narrow.hours else "")


def _bare(noun: str) -> str:
    """"how many open tasks" as "open tasks"."""
    return noun.removeprefix("how many ").removeprefix("how much ")


def _part(ask: Ask, bare: str, kept: str, verb: str) -> str:
    """What a share is of: a state says its own verb ("reminders are open"), a whole needs none, the rest say who did it."""
    key = ask.things[0]
    if key in _SHARED:
        return f"{_SHARED[key]}{kept}"
    return f"{bare}{kept}{'' if key in ('notes', 'words', 'storage') else verb}"


def _against(kept: list[str], when: list[str]) -> str:
    """The sides of a comparison: the second drops the word it shares with the first ("in May with June")."""
    first, *rest = _sides(kept, when)
    return " with ".join(["".join(first), *(f"{k}{w}".removeprefix(" in " if w else " ") for k, w in rest)])


def question(ask: Ask, today: date, first_day: int = 0) -> str:
    """The question in full, which reads back as the same `Ask`: what the thread keeps, what Chat is handed, and what a
    follow-on is read after."""
    noun, did, have = _ASKED[ask.things[0]]
    noun = " and ".join([noun, *(_ASKED[key][0].removeprefix("how many ") for key in ask.things[1:])])
    kept = [_narrow_asked(one) for one in ask.narrows]
    when = [f" {said}" if (said := stats_period.words(one, today, first_day)) else "" for one in ask.periods] or [""]
    verb = f" {did if when[0] else have}"
    tail = f"{kept[0]}{verb}{when[0]}"
    unit = UNIT_SAID.get(ask.by, ask.by)
    of = " and ".join(_NOUN.get(key) or _bare(_ASKED[key][0]) for key in ask.things)
    said: dict[str, Callable[[], str]] = {
        "count": lambda: f"{noun}{tail}",
        "why": lambda: f"{noun}{tail}",
        "group": lambda: f"{of}{kept[0]} by {unit}{when[0]}",
        "end": lambda: f"which {unit} has the {'fewest' if ask.least else 'most'} {of}{kept[0]}{when[0]}",
        "compare": lambda: f"compare {of}{_against(kept, when)}",
        "average": lambda: f"average {'words' if ask.per == 'note' else of}{kept[0]} per {ask.per}{f' by {unit}' if ask.by else ''}{when[0]}",
        "share": lambda: f"what share of my {_part(ask, _bare(noun), kept[0], verb)}{when[0]}",
        "size": lambda: f"how much space {verb.strip() if ask.things[0] == 'storage' else f'do my {_bare(noun)} take up'}{when[0]}",
        "streak": lambda: f"what is my {'current' if ask.per == 'current' else 'longest'} streak{when[0]}",
        "last": lambda: f"{'how long since' if ask.since else 'when did'} I last {_did(ask)}{kept[0]}{when[0]}",
        "first": lambda: f"when did I first {_did(ask)}{kept[0]}{when[0]}",
        "longest": lambda: f"what is my {'most linked' if ask.things[0] == 'linked' else 'shortest' if ask.least else 'longest'} note{kept[0]}{when[0]}",
        "summary": lambda: f"summary{when[0] or ' of my notebook'}",
        "next": lambda: "when is my next reminder",
        "usage": lambda: "which features do I use most",
        "unused": lambda: "which features have I never used",
    }
    text = said[ask.op]()
    return text[0].upper() + text[1:] + "?"


def _sides(kept: list[str], when: list[str]) -> list[tuple[str, str]]:
    n = max(len(kept), len(when))
    return [(kept[min(i, len(kept) - 1)], when[min(i, len(when) - 1)]) for i in range(n)]


#: "How long since I last wrote", beside "when did I last write".
_PAST = {"write": "wrote", "make": "made", "set": "set", "use": "used", "add": "added"}


def _did(ask: Ask) -> str:
    """"write notes", "finish reminders": the doing of a thing, for "when did I last"."""
    noun, did, _ = _ASKED[ask.things[0]]
    verb = did.removeprefix("did I ").removeprefix("do I ").removeprefix("were ")
    first, _, rest = verb.partition(" ")
    first = _PAST.get(first, f"{first}ed") if ask.since else first
    return f"{first} {_bare(noun)}" + (f" {rest}" if rest else "")
