"""What a `query_run.Found` is in words: the figure first, what was understood ("12 notes with no tag, newest first"),
and the things themselves, each with what was asked about it. No model; every figure is one the plan measured (L-chat-3660)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time

from tessellate.ai import clock_words, realise, recognise_repeats
from tessellate.ai.query_kinds import KINDS, Book, Field
from tessellate.ai.query_read import Cond, Plan, Unread
from tessellate.ai.query_run import Found, day_of, kept, met, run, size_of
from tessellate.ai.stats_phrase import size as bytes_said

#: How many things one answer names; the rest are counted.
LISTED = 25
#: What each field is called when a thing leads or trails by it: (most, least).
_ENDS = {"words": ("longest", "shortest"), "duration_ms": ("longest", "shortest"), "messages": ("longest", "shortest"), "size": ("biggest", "smallest"), "size_bytes": ("biggest", "smallest"),
         "created_at": ("newest", "oldest"), "due_at": ("latest", "earliest"), "notes": ("most used", "least used"), "links": ("most linked", "least linked"), "updated_at": ("last changed", "longest unchanged"), "done_at": ("last", "first"), "access_count": ("most opened", "least opened")}


@dataclass(frozen=True)
class Said:
    text: str
    """Markdown, each thing linked to where it opens."""
    plain: str
    """The same with no links, for a place that draws none."""
    plan: Plan
    value: float | None = None
    facts: list[dict] = field(default_factory=list)
    next: list[str] = field(default_factory=list)
    found: Found | None = None


def _number(n: float) -> str:
    return f"{n:,.0f}" if n == int(n) else f"{n:,.1f}" if n >= 0.95 else f"{n:,.2f}"


def _long(ms: float) -> str:
    seconds = round(ms / 1000)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    parts = [(hours, "h"), (minutes, "min"), (seconds, "s")]
    return " ".join(f"{n} {unit}" for n, unit in parts if n) or "0 s"


def _day(value: object, today: date, *, clock: bool = False) -> str:
    if isinstance(value, datetime):
        near = {0: "today", 1: "tomorrow", -1: "yesterday"}.get((value.date() - today).days, "") if clock else ""
        said = near or realise.say_day(value.date(), today, weekday=clock)
        return f"{said} at {clock_words.clock_time(value)}" if clock and value.time() != time.min else said
    return realise.say_day(value, today, weekday=False) if isinstance(value, date) else str(value)


def _birthday(stored: str) -> str:
    day = date(int(stored[:4]) if stored[0] != "-" else 2000, int(stored[-5:-3]), int(stored[-2:]))
    return realise.day_and_month(day) + (f" {stored[:4]}" if stored[0] != "-" else "")


def measured(one: Field, n: float) -> str:
    """A figure of this field with its unit: "86 words", "1.2 MB", "4 min 10 s", "3 tags"."""
    if one.type == "bytes":
        return bytes_said(int(n)) if n else "0 bytes"
    if one.type == "ms":
        return _long(n)
    if one.key == "access_count":
        return f"{_number(n)} time{'' if n == 1 else 's'} opened"
    return f"{_number(n)} {_noun(one, n)}"


def _noun(one: Field, n: float) -> str:
    if one.key == "boxes":  # each line of a checklist, where the note as a whole has one
        return "item on its checklist" if n == 1 else "items on its checklist"
    many = one.called[0]
    return many if n != 1 or not many.endswith("s") else {"things on it": "thing on it", "steps done": "step done", "tasks left": "task left", "steps left": "step left"}.get(many, many[:-1])


#: Fields a list says in words of their own.
_CELL: dict[str, Callable[[str], str]] = {"birthday": _birthday, "recurring": recognise_repeats.rule_words, "priority": "{} priority".format, "note": "in {}".format}


def _listed(*said: str) -> str:
    return ", ".join(s for s in said if s)


def _cell(row: dict, one: Field, today: date, *, counts: bool = False) -> str:
    """The field as a list says it beside a name, "" where there is nothing to say."""
    value = row.get(one.key)
    if value in (None, "", []) or one.type == "dates" or one.key == "priority" and value == "normal":
        return ""
    if one.key in _CELL:
        return _CELL[one.key](str(value))
    if one.type == "date":
        lead = {"due_at": "due ", "target_date": "due ", "done_at": "finished ", "updated_at": "changed ", "last_opened_at": "last opened ", "last_used": "last used "}.get(one.key, "")
        return lead + _day(value, today, clock=one.key == "due_at")
    if one.type == "names":
        return f"{len(value)} {_noun(one, len(value))}" if counts or one.key in ("notes", "links", "steps", "cards", "files") else ", ".join(map(str, value))
    if one.type == "flag":
        return one.called[0] if value else ""
    return measured(one, float(value)) if one.number else str(value)


#: One thing's field told in a sentence, by the field or by its type; the rest are told by `_Teller.fact`.
_FACTS = {
    **dict.fromkeys(("title", "name"), "It is called {name}."), **dict.fromkeys(("phone", "email", "address", "link"), "{name}'s {what} is {said}."), **dict.fromkeys(("category", "space", "folder", "group_name"), "{name} is in {said}."), **dict.fromkeys(("mime", "file_type"), "{name} is {a} {said} file."),
    "description": "{name}: {said}.", "target_date": "{name} is due {said}.", "updated_at": "{name} was last changed on {said}.", "done_at": "{name} was finished on {said}.", **dict.fromkeys(("last_opened_at", "opened_at"), "{name} was last opened on {said}."),
    "ms": "{name} is {said} long.", "bytes": "{name} is {said}.", "access_count": "You have opened {name} {said} time{s}.", "note": "{name} is in the note {said}.", "location": "{name} is at {said}.", "priority": "{name} is {said} priority.", "birthday": "{name}'s birthday is {said}.",
}
#: The same where there is nothing there.
_WITHOUT = {**dict.fromkeys(("phone", "email", "address", "link"), "There is no {what} for {name}."), "done_at": "No, {name} is not finished.", "access_count": "You have not opened {name} yet.", "priority": "{name} is normal priority."}


def _of_one(said: str) -> str:
    """The words that follow a noun, after one of it."""
    said = re.sub(r"\bthat (mention|start|end|do|repeat)\b", lambda m: f"that {'does' if m[1] == 'do' else m[1] + 's'}", said)
    return said.replace("after they were due", "after it was due").replace("nothing in them", "nothing in it")


def _of_the_stretch(which: str, days: int, out_of: int, stretch: str) -> str:
    """The days written on set against the days there were: the missed ones, all of them or not, or the share."""
    if which == "missed":
        missed = max(out_of - days, 0)
        return f"You wrote nothing on {_number(missed)} of {stretch}." if missed else f"None: you wrote on all of {stretch}."
    if which == "whole":
        return f"Yes, you wrote on all of {stretch}." if days >= out_of else f"No, you wrote on {_number(days) if days else 'none'} of {stretch}."
    return f"You wrote on {_number(days)} of {stretch}, {round(100 * days / max(out_of, 1))}%."


class _Teller:
    def __init__(self, found: Found, book: Book, linked: bool) -> None:
        self.found, self.plan, self.book, self.linked = found, found.plan, book, linked
        self.kind = KINDS[self.plan.kind]
        self.fields = book.fields(self.plan.kind)
        self.today = book.now.date()

    # -- names
    def name(self, row: dict) -> str:
        title = " ".join(str(row["_title"]).split())
        if self.linked and row.get("_open"):
            safe = title.replace("[", "(").replace("]", ")")
            return f"[**{safe}**]({row['_open'].replace(' ', '%20')})"
        return f"**{title}**" if self.linked else title

    def line(self, row: dict) -> str:
        return ", ".join([self.name(row), *self.cells(row)])

    def cells(self, row: dict) -> list[str]:
        """What is said of a thing in a list, after its name."""
        beside = [key for key in self.plan.beside if key in self.fields]
        keys = [*beside, *(key for key in self._said_of_each() if key not in beside)]
        cells = [self._told(row, key) if key in beside else _cell(row, self.fields[key], self.today, counts=key == self.plan.sort)
                 for key in keys if key in self.fields]
        #: Cut after the empty ones go, so one with nothing to say takes no place ("low priority" on a finished reminder).
        return [said for said in dict.fromkeys(cells) if said][: 3 + len(self.plan.tells) + len(beside)]

    def _said_of_each(self) -> list[str]:
        """The fields a line may say, the ones the question turned on first."""
        finished = ["done_at"] if any(c.key == "done" and c.op == "true" for c in self.plan.conds) else []
        shows = [key for key in self.kind.shows if key != "type" or not self.plan.part]  # each is a mind map
        return list(dict.fromkeys([*([self.plan.sort] if self.plan.sort else []), *finished, *(c.key for c in self.plan.conds if c.op in ("over", "under", "least", "most", "exactly", "within", "late", "ahead", "month", "has", "any")), *self.plan.tells, *shows]))

    def _told(self, row: dict, key: str) -> str:
        """A field asked for beside each name: the names of the notes linked to it, and not how many there are."""
        one, value = self.fields[key], row.get(key)
        if one.type == "names" and value and key not in ("tags", "space"):
            return f"{one.called[0]}: {realise.join_items([str(v) for v in value])}"
        return _cell(row, one, self.today)

    def noun(self, n: float, plan: Plan | None = None) -> str:
        plan = plan or self.plan
        kind = KINDS[plan.kind]
        one, many = (plan.part.one, plan.part.many) if plan.part else (kind.one, kind.many)
        return one if n == 1 else many

    def scope(self, n: float = 2, plan: Plan | None = None, *, but: Cond | None = None) -> str:
        """"open reminders due next week": the rows as they were asked for."""
        plan = plan or self.plan
        first = [c.said for c in plan.conds if c.first and c is not but]
        rest = [c.said for c in plan.conds if not c.first and c.said and c is not but]
        #: "3 notes in Uni with no links": where they are goes with the noun.
        where = next((s for s in rest if s.startswith("in ")), "")
        after = [s for s in rest if s != where]
        out = " ".join(filter(None, [*first, self.noun(n, plan), where, realise.join_items(after) if len(after) > 2 else " and ".join(after)]))
        return _of_one(out) if n == 1 else out

    def written(self) -> str:
        """The stretch of days, where that is all a question asks of notes: "You wrote 4 notes this week"."""
        after = [c for c in self.plan.conds if not c.first]
        dated = self.plan.kind == "note" and len(after) == 1 and after[0].key == "created_at" and after[0].op in ("within", "hours") and after[0].said.startswith("made ")
        return after[0].said if dated else ""

    def have(self, n: float, said: str = "") -> str:
        """ "You have 7 open reminders", "You wrote 4 notes this week"."""
        scope, when = self.scope(n), self.written()
        return f"You wrote {said or _number(n)} {scope.replace(when, when[5:], 1)}" if when else f"You have {said or _number(n)} {scope}"

    def days_written(self) -> str:
        """The days with something written: how many, which, which part of the stretch, or how many had none."""
        days, which = int(self.found.value or 0), self.plan.tells
        if not which:
            return f"On {_number(days)} {'day' if days == 1 else 'days'}, with {_number(self.found.total)} {self.scope(self.found.total)}."
        made = Counter(filter(None, (day_of(row.get("created_at")) for row in self.found.rows)))
        held = next((c for c in self.plan.conds if c.key == "created_at" and c.op == "within"), None)
        first, last = held.value if held else (min(made, default=self.today), self.today)
        when = held.said.removeprefix("made ") if held else "since your first note"
        if which == ("listed",):
            return self._days_listed(made, when)
        out_of = (min(last, self.today) - first).days + 1
        stretch = f"the {_number(out_of)} days {when}{' so far' if last > self.today else ''}" if out_of > 1 else when
        return _of_the_stretch(which[0], days, out_of, stretch)

    def _days_listed(self, made: Counter, when: str) -> str:
        if not made:
            return f"You wrote on no day {when}."
        said = [realise.say_day(day, self.today, short=True) + (f" ({n} notes)" if n > 1 else "") for day, n in sorted(made.items())]
        return f"You wrote on {_number(len(made))} {'day' if len(made) == 1 else 'days'} {when}: {realise.join_items(said)}."

    # -- answers
    def say(self) -> tuple[str, float | None]:
        plan = self.plan
        if plan.agg == "tell":
            return self.told(), None
        if not self.found.total and plan.agg not in ("sum",) and not (plan.agg == "days" and plan.tells):
            return self.nothing(), 0
        if plan.group:
            return self.groups(), None
        if plan.agg == "days":
            return self.days_written(), self.found.value or 0
        if plan.agg == "count":
            return self.count(), self.found.value
        if plan.agg in ("sum", "average", "median"):
            return self.figure(), self.found.value
        if plan.sort and plan.limit == 1:
            return self.end(), None
        return self.listing(), self.found.total

    def count(self) -> str:
        n, plan = int(self.found.value or 0), self.plan
        if plan.kind == "document" and (split := self.code_apart(n)):
            return split
        lead = f"{self.have(n)}."
        if plan.kind in ("reminder", "goal") and (opened := self.how_many_open(n)) is not None:
            return f"{lead}{opened}"
        if plan.kind != "reminder" and plan.conds and n and not self.written():
            return f"{lead} {self.a_few(n)}"
        return self.maps_apart(n) or lead

    def maps_apart(self, n: int) -> str:
        """ "You have 2 boards and 1 mind map": each by its own name, in Chat and in Statistics alike."""
        maps = 0 if self.plan.part else sum(bool(r.get("map")) for r in self.found.rows)  # only a board has one
        both = f"{_number(n - maps)} {self.noun(n - maps)} and {_number(maps)} mind map{'' if maps == 1 else 's'}"
        return f"You have {self.scope(n).replace(self.noun(n), both, 1)}." if 0 < maps < n else ""

    def a_few(self, n: int) -> str:
        those = {1: "It is", 2: "They are", 3: "They are"}.get(n, "The newest are" if self.plan.kind == "note" else "Among them are")
        return f"{those} {realise.join_items([self.name(r) for r in self.found.rows[:3]])}."

    def how_many_open(self, n: int) -> str | None:
        """How many of them are done with, None where the question has already said which it wants."""
        if any(c.key in ("done", "done_at") or c.op == "late" for c in self.plan.conds):
            return None
        still = sum(not r.get("done") for r in self.found.rows)
        return f" {_number(still)} {'is' if still == 1 else 'are'} open and {_number(n - still)} finished." if 0 < still < n else ""

    def code_apart(self, n: int) -> str:
        """A code file is kept as a document and is not what a person means by one: each is counted by its own name."""
        code = sum(bool(r.get("code")) for r in self.found.rows)
        if self.plan.part or not 0 < code < n or any(c.key == "file_type" for c in self.plan.conds):
            return ""
        scripts = KINDS["document"].parts[0]
        both = f"{_number(n - code)} {self.noun(n - code)} and {_number(code)} {scripts.one if code == 1 else scripts.many}"
        return f"You have {self.scope(n).replace(self.noun(n), both, 1)}."

    def figure(self) -> str:
        one, n, value = self.fields.get(self.plan.measure), self.found.total, self.found.value or 0
        if one is None:
            return self.count()
        if not n:
            return self.nothing()
        where = self.scope(n)
        if self.plan.agg == "median":
            said = measured(one, value) if one.type in ("bytes", "ms") else f"{_number(value)} {one.called[0]}"
            return f"The middle one of your {_number(n)} {where} has {said}: half have more and half fewer."
        if self.plan.agg == "average":
            each = f"{_number(value)} {one.called[0]}" if not (one.type in ("bytes", "ms") or one.key == "access_count") else measured(one, value)
            return f"Your {self.scope()} average {each}, across {_number(n)} {self.noun(n)}." if n != 1 else f"Your one {where} has {each}."
        return self.in_all(one, value, n, where)

    def in_all(self, one: Field, value: float, n: int, where: str) -> str:
        if one.key == "links":
            return f"There {'is' if value == 1 else 'are'} {_number(value)} {'link' if value == 1 else 'links'} between your {where}." if not self.plan.conds else f"{_number(value)} links on your {_number(n)} {where}."
        if one.key == "access_count":
            return f"{_number(value)} times in all, across {_number(n)} {where}."
        if one.key == "left":
            return self.tasks_left(value)
        return f"{measured(one, value)} in all, across {_number(n)} {where}."

    def tasks_left(self, value: float) -> str:
        holding = sum(bool(r.get("left")) for r in self.found.rows)
        return f"You have {_number(value)} open {'task' if value == 1 else 'tasks'}, in {_number(holding)} {self.scope(holding)}.{self.tasks_elsewhere(value)}"

    def tasks_elsewhere(self, value: float) -> str:
        """The documents' boxes and the goals' steps, which a list of what is open holds too (L-chat-745)."""
        if self.plan.conds:
            return ""
        papers = sum(len(row["left"]) for row in self.book.rows("document"))
        steps = sum(len(row["left"]) for row in self.book.rows("goal") if not row["done"])
        others = [said for n, said in ((papers, f"{papers} in your documents"), (steps, f"{steps} goal {'step' if steps == 1 else 'steps'}")) if n]
        return f" With {' and '.join(others)}, that is {_number(value + papers + steps)} in all." if others else ""

    def ago(self, at: object) -> str:
        """" (17 months ago)": how long since, where it is long enough to be asked."""
        days = (self.today - at.date()).days if isinstance(at, datetime) else 0
        if "ago" in self.plan.tells and days:
            return f" ({_number(days)} day{'' if days == 1 else 's'} ago)"
        n, unit = (days // 365, "year") if days >= 730 else (round(days / 30.4), "month") if days >= 60 else (days // 7, "week") if days >= 14 else (days, "day")
        return f" ({_number(n)} {unit}{'' if n == 1 else 's'} ago)" if days > 1 else ""

    def end(self) -> str:
        row = self.found.rows[0]
        if self.plan.sort == "next_birthday":
            on = row["next_birthday"]
            born = str(row["birthday"])
            turns = f", when they turn {on.year - int(born[:4])}" if born[0] != "-" else ""
            return f"The next birthday is {self.name(row)}'s, on {realise.say_day(on, self.today, weekday=True)}{turns}."
        if self.plan.sort == "_title":
            return f"First by name is {self.line(row)}."
        one, down = self.fields[self.plan.sort], self.plan.down
        nth = ("", "second ", "third ", "fourth ", "fifth ")[self.plan.skip]
        if one.key in ("due_at", "target_date"):
            scope = self.due_first()
        elif one.key in _ENDS and (one.key != "notes" or self.plan.kind == "tag"):  # a tag is used, and a category holds
            scope = f"{nth}{_ENDS[one.key][0 if down else 1]} {self.scope(1)}"
        else:
            scope = f"{self.scope(1)} with the {nth}{'most' if down else 'fewest'} {one.called[0]}"
        since = self.ago(row.get(one.key)) if one.key in ("created_at", "updated_at", "last_opened_at") else ""
        first, *rest = self.cells(row) or [""]
        if since and "ago" in self.plan.tells:
            return f"It has been {since.strip(' ()').removesuffix(' ago')}. Your {scope} is {_listed(self.name(row), first, *rest)}."
        return f"Your {scope} is {_listed(self.name(row), first + since, *rest)}.{self.beside()}"

    def beside(self) -> str:
        """What is as far along as the one named, and the mind map changed after it."""
        level = f" It is level with {self.level_with()}." if self.found.level else ""
        return level + (f" You changed the mind map {self.name(self.found.after)} after it." if self.found.after else "")

    def level_with(self) -> str:
        """The others as far along as the one named: by name where they are few."""
        n, key = self.found.level, self.plan.sort
        if n > 3:
            return f"{_number(n)} others"
        lead = size_of(self.found.rows[0].get(key))
        every = run(replace(self.plan, limit=None, skip=0), self.book).rows
        return realise.join_items([self.name(r) for r in every if r is not self.found.rows[0] and size_of(r.get(key)) == lead][:n]) or f"{_number(n)} other{'' if n == 1 else 's'}"

    def due_first(self) -> str:
        if any(c.op == "late" for c in self.plan.conds):
            return f"most {self.scope(1)}"
        due = self.found.rows[0].get("due_at")
        word = "earliest" if isinstance(due, datetime) and due.date() < self.today else "next"
        return f"{word} {self.scope(1, but=next((c for c in self.plan.conds if c.op == 'ahead'), None))}"

    def listing(self) -> str:
        plan, total = self.plan, self.found.total
        rows = self.found.rows[: LISTED * 2 if plan.table or plan.sort and not plan.limit else LISTED]  # put in order, or laid out, to be read through
        if plan.skip and not rows:
            return f"{self.have(total)}, so none are left after the first {plan.skip}."
        lead = self._lead(rows)
        if plan.asks_any and not (plan.sort or plan.limit):
            lead = f"Yes, {lead[:1].lower()}{lead[1:]}"
            if total == 1:
                return f"Yes, one: {self.line(rows[0])}."
        if plan.table:
            return f"{lead}:\n\n{self.table(rows)}"
        if total == 1 and rows:
            return f"{self.have(1, 'one')}: {self.line(rows[0])}."
        return f"{lead}:\n\n" + "\n".join(f"- {self.line(r)}" for r in rows)

    def _lead(self, rows: list[dict]) -> str:
        plan, total, order = self.plan, self.found.total, self.order()
        if plan.skip and rows:
            lead = f"{self.noun(2).capitalize()} {plan.skip + 1} to {plan.skip + len(rows)} of {_number(total)}{order}"
        elif plan.limit and (ahead := next((c for c in plan.conds if c.op == "ahead"), None)) and not plan.down:
            lead = f"Your next {realise.count_word(len(rows))} {self.scope(len(rows), but=ahead)}"
        elif plan.limit and len(rows) < total:
            lead = f"Your {realise.count_word(len(rows))} {_ENDS.get(plan.sort, ('top', 'bottom'))[0 if plan.down else 1]} {self.scope(len(rows))}"
        else:
            lead = f"{self.have(total)}{order if total > 1 else ''}"
            if total > len(rows):
                lead += f". Here are the first {len(rows)}"
        return lead

    def _columns_with_something(self, rows: list[dict]) -> list[str]:
        first = [self.plan.sort] if self.plan.sort else []
        return [key for key in dict.fromkeys([*first, *(self.kind.tabled or self.kind.shows)]) if key in self.fields and any(self.under(row, key) for row in rows)][:2]

    def table(self, rows: list[dict]) -> str:
        """The rows under the columns asked for, or the two a list of these says first."""
        keys = [key for key in self.plan.table if key in self.fields and key not in ("title", "name")] or self._columns_with_something(rows)
        named = {"due_at": "Due", "file_type": "Type", **({"updated_at": "Edited"} if self.plan.kind == "document" else {})}
        head = [self.kind.one.capitalize(), *(named.get(key) or self.fields[key].called[0].capitalize() for key in keys)]
        cells = [[self.name(row), *(self.under(row, key) for key in keys)] for row in rows]
        return "\n".join("| " + " | ".join(cell.replace("|", "\\|") for cell in line) + " |" for line in (head, ["---"] * len(head), *cells))

    def under(self, row: dict, key: str) -> str:
        """A field as its column says it: "Friday at 9am" and not "due Friday at 9am", which the heading says."""
        one, value = self.fields[key], row.get(key)
        if one.type == "date":
            return _day(value, self.today, clock=key in ("due_at", "done_at")) if value else ""
        if one.type == "flag":
            return "yes" if value else "no"
        if one.type == "number":
            return _number(value or 0)
        if one.type == "names" and key not in ("tags", "space"):
            return _number(len(value or ()))
        return ", ".join(map(str, value or ())) if one.type == "names" else _cell(row, one, self.today)

    def order(self) -> str:
        plan = self.plan
        finished = any(c.key == "done" and c.op == "true" for c in plan.conds)
        if plan.sort:
            pair = {"words": ("longest first", "shortest first"), "things": ("biggest first", "smallest first"), "updated_at": ("last changed first", "longest unchanged first"), "created_at": ("newest first", "oldest first"), "due_at": ("latest first", "soonest first"), "target_date": ("latest first", "soonest first"), "_title": ("Z to A", "A to Z"), "next_birthday": ("last first", "the next one first"), "notes": (("most used first", "least used first") if plan.kind == "tag" else ("most first", "fewest first"))}.get(plan.sort) or tuple(f"{end} first" for end in _ENDS.get(plan.sort, ("most", "fewest")))
            #: What is finished is no longer coming up: the first of it is the oldest.
            if plan.sort == "due_at" and not plan.down and finished:
                return ", oldest first"
            return f", {pair[0 if plan.down else 1]}"
        if finished:
            return ", latest first"
        if any(c.key == "updated_at" and c.op == "within" for c in plan.conds):
            return ", last changed first"
        return {"reminder": ", soonest first", "goal": "", "tag": ", most used first", "category": ", biggest first", "contact": "", "space": ""}.get(plan.kind, ", newest first")

    def groups(self) -> str:
        plan, groups = self.plan, self.found.groups
        grain, _, key = plan.group.rpartition(":")
        by = grain or ("each one" if plan.group == "each" else self.fields[key].called[0].removesuffix("s"))
        if not self.found.total:
            return self.nothing()
        if not any(name for name, *_ in groups):
            return f"None of your {self.scope()} {'has' if self.found.total == 1 else 'have'} a {by}."
        one = self.fields.get(plan.measure)
        if not one and (led := self.group_that_leads(grain)):
            return led
        shape = "- {}: {}" if one else "- {} ({})"
        lines = [shape.format(name or f"No {by}", measured(one, n) if one and one.type in ("bytes", "ms") else _number(n)) for name, n, _ in groups[:LISTED * 2]]
        if len(groups) > len(lines):
            lines.append(f"- and {_number(len(groups) - len(lines))} more")
        return f"{self.group_lead(grain, by, one)}\n\n" + "\n".join(lines)

    def group_lead(self, grain: str, by: str, one: Field | None) -> str:
        plan, of = self.plan, f"your {self.scope()}"
        if plan.group == "each":
            return f"{one.called[0].capitalize() if one else 'Things'} on each of {of}, most first:"
        order = "" if grain and not plan.sort else ", fewest first" if plan.sort and not plan.down else ", most first"
        if one is None:
            return f"Your {self.scope()} by {by}{order}:"
        return f"{f'Average {one.called[0]} of' if plan.agg == 'average' else f'{one.called[0].capitalize()} in'} {of} by {by}{order}:"

    def group_that_leads(self, grain: str) -> str:
        """"Which category has the most notes": the one, and any level with it; "" where the split itself was asked for."""
        plan, (name, n, _) = self.plan, self.found.groups[0]
        most = "most" if plan.down else "fewest"
        if plan.limit == 1 and not grain:
            level = [g for g in self.level_groups() if g != name]
            same = f" So {'does' if len(level) == 1 else 'do'} {_some(level)}." if level else ""
            return f"{name} has the {most} {self.noun(2)}: {_number(n)}.{same}"
        if grain == "weekday" and plan.sort:
            return f"You make most {self.noun(2)} on a {name}: {_number(n)} of {_number(self.found.total)}."
        if grain and plan.sort and plan.limit == 1:
            return f"You made the {most} {self.noun(2)} {'in' if grain != 'day' else 'on'} {name}: {_number(n)} of {_number(self.found.total)}."
        return ""

    def level_groups(self) -> list[str]:
        """The groups as big as the one that leads."""
        every = run(replace(self.plan, limit=None, skip=0), self.book).groups
        return [name for name, n, _ in every if name and n == self.found.groups[0][1]]

    # -- one thing's own fields
    def told(self) -> str:
        if not self.found.rows:
            return "That is not in your notebook any more."
        row = self.found.rows[0]
        if not self.plan.tells:
            lines = [f"- {f.called[0].capitalize()}: {said}" for f in self.fields.values() if (said := self.value(row, f))]
            return f"{self.name(row)}, a {self.noun(1)}:\n\n" + "\n".join(lines)
        if self.plan.tells == ("late",):
            return self.whether_late(row)
        first, *rest = (self.fact(row, self.fields[key]) for key in self.plan.tells)
        #: Named once: "Dentist check-up is Tuesday at 2pm. It is at 12 Station Street." A person keeps their name.
        named = f"{self.name(row)} "
        return " ".join([first, *(said if self.plan.kind == "contact" or not said.startswith(named) else f"It {said[len(named):]}" for said in rest)])

    def whether_late(self, row: dict) -> str:
        due = next(k for k in ("due_at", "target_date") if k in self.fields)
        if row.get("done"):
            return f"No, {self.name(row)} is finished."
        if not row.get(due):
            return f"No, {self.name(row)} has no due date."
        late = met(row, Cond(due, "late"), self.book.now)
        return f"{'Yes' if late else 'No'}, {self.name(row)} {'was' if late else 'is'} due {self.value(row, self.fields[due])}."

    def value(self, row: dict, one: Field) -> str:
        value = row.get(one.key)
        if value in (None, "", [], False) or one.type == "dates" or one.key in ("title", "name") or one.key == "ocr_text" and len(str(value)) > 200:
            return ""
        if one.type == "names":
            return ", ".join(map(str, value))
        if one.type == "flag":
            return "yes"
        if one.key == "created_at" and self.plan.tells == ("created_at",) and isinstance(value, datetime):
            return realise.say_day(value.date(), self.today, weekday=True)
        if one.type == "date":
            return _day(value, self.today, clock=one.key in ("due_at", "end_at"))
        if one.key == "birthday":
            return _birthday(str(value))
        return measured(one, float(value)) if one.type in ("bytes", "ms") else _number(float(value)) if one.number else str(value)

    @staticmethod
    def with_reasons(row: dict, names: list[str], said: str) -> str:
        """How many notes, and each with the reason kept for it; as `said` where none has one."""
        if whys := row.get("_reasons"):
            said = "; ".join(f"{name} ({whys[name].strip().rstrip('.')})" if name in whys else name for name in names)
        return f"{_number(len(names))} {'note' if len(names) == 1 else 'notes'}: {said}"

    def fact(self, row: dict, one: Field) -> str:
        name, value, said, what = self.name(row), row.get(one.key), self.value(row, one), one.called[0]
        if one.type == "flag":
            return f"{'Yes' if value else 'No'}, {name} is {'' if value else 'not '}{what}."
        if self.plan.kind == "goal" and one.key in ("steps_done", "left") and row["steps"]:
            return self.steps_so_far(name, row)
        if not self.is_there(one, value):
            return _WITHOUT.get(one.key, "{name} has no {what}.").format(name=name, what=what)
        if self.in_words(one):
            return self.fact_in_words(one, name, said, value)
        if one.key == "links":
            return f"{name} is linked to {self.with_reasons(row, value, said)}."
        if one.type == "names":
            return f"{name} has {_number(len(value))} {_noun(one, len(value))}: {said}."
        if one.key == "due_at" and row.get("done"):
            return f"{name} was due {said}, and is ticked off."
        if one.type == "date":
            return f"{name} {self.on_the_day(row, one)} {said}."
        return f"{name} has {said} {_noun(one, float(value))}."

    @staticmethod
    def is_there(one: Field, value: object) -> bool:
        return value not in (None, "", []) and (one.key, value) not in (("priority", "normal"), ("access_count", 0))

    @staticmethod
    def in_words(one: Field) -> bool:
        return one.key in _FACTS or one.type in _FACTS or one.type not in ("names", "date") and not one.number

    def on_the_day(self, row: dict, one: Field) -> str:
        due = "is" if row.get("kind") == "event" else "is due"
        return {"due_at": due, "created_at": f"was {self.kind_verb()} on"}.get(one.key, f"has its {one.called[0]} on")

    @staticmethod
    def steps_so_far(name: str, row: dict) -> str:
        left = f"Left to do: {'; '.join(row['left'])}" if row["left"] else "Nothing is left to do"
        return f"{name} has {_number(row['steps_done'])} of {_number(len(row['steps']))} steps done. {left}."

    def fact_in_words(self, one: Field, name: str, said: str, value: object) -> str:
        shape = _FACTS.get(one.key) or _FACTS.get(one.type)
        if shape:
            return shape.format(name=name, what=one.called[0], said=said, a="an" if said[:1].lower() in "aeiou" else "a", s="" if value == 1 else "s")
        return f"The {one.called[0]} of {name} is {said.rstrip('.')}." if len(said) < 160 else f"The {one.called[0]} of {name}: {said}"

    def kind_verb(self) -> str:
        return {"note": "written", "file": "attached", "recording": "recorded", "bookmark": "saved", "contact": "added", "chat": "started"}.get(self.plan.kind, "made")

    # -- nothing found
    def nothing(self) -> str:
        """No, and what there is instead: every one has it, or how many there are without the last thing asked."""
        plan = self.plan
        if finished := self.only_finished():
            return finished
        if self.nothing_waits():
            return "You have no reminders waiting."
        lacks = [c for c in plan.conds if c.op == "lacks"]
        if lacks and (all_have := self.all_have(lacks)):
            return all_have
        nots = [c for c in plan.conds if c.op == "not"]
        rest = replace(plan, conds=tuple(c for c in plan.conds if c not in nots))
        if len(nots) == 1 and (n := len(kept(rest, self.book))) > 1:
            return f"None. All your {self.scope(n, rest)} are {nots[0].said.removeprefix('not ')}."
        return self.none_at_all()

    def none_at_all(self) -> str:
        none = self.have(0, "no") + ("" if self.plan.conds or self.plan.part else " yet")
        return f"No, {none[:1].lower()}{none[1:]}." if self.plan.asks_any else f"{none}."

    def nothing_waits(self) -> bool:
        """"What is my next reminder" with none ahead."""
        plan = self.plan
        return plan.kind == "reminder" and not plan.asks_any and {(c.key, c.op) for c in plan.conds} in ({("done", "false"), ("due_at", "ahead")}, {("due_at", "ahead")})

    def only_finished(self) -> str:
        """None that are open, and the finished ones there are."""
        plan = self.plan
        shut = replace(plan, conds=tuple(c for c in plan.conds if (c.key, c.op) != ("done", "false")), agg="", sort="", limit=None)
        if shut.conds in ((), plan.conds) or any(c.op in ("late", "ahead") for c in plan.conds):
            return ""
        rows = kept(shut, self.book)
        named = realise.join_items([self.name(r) for r in rows[:5]])
        return f"None that {'is' if len(rows) == 1 else 'are'} open. {_number(len(rows))} finished {self.scope(len(rows), shut)}: {named}." if rows else ""

    def all_have(self, lacks: list[Cond]) -> str:
        """"None. All your 7 notes in Work have a tag.\""""
        rest = replace(self.plan, conds=tuple(c for c in self.plan.conds if c not in lacks))
        n = len(kept(rest, self.book))
        one = self.fields.get(lacks[0].key)
        if not n or one is None:
            return ""
        lead = f"None. All your {self.scope(n, rest)}" if n > 1 else f"None. Your one {self.scope(1, rest)}"
        if one.key in ("note", "space"):
            return f"{lead} {'are' if n > 1 else 'is'} {'on' if one.key == 'note' else 'in'} a {one.key}."
        them, thing = "them" if n > 1 else "it", one.called[0]
        its = {"links": "a link", "files": "a file", "tags": "a tag", "messages": f"messages in {them}", "words": f"words in {them}"}
        what = its.get(one.key) or f"{'an' if thing[0] in 'aeiou' else 'a'} {thing.removesuffix('s') if one.type == 'names' else thing}"
        return f"{lead} {'have' if n > 1 else 'has'} {what}."


# --- two sides
def _against(plan: Plan, book: Book, linked: bool) -> tuple[str, float | None]:
    tellers = [_Teller(run(side, book), book, linked) for side in plan.sides]
    if plan.sides[0].agg == "tell":
        return _the_bigger(plan, tellers), None
    figures = [t.found.value or 0 for t in tellers]
    if plan.agg == "both":
        return f"{_number(sum(figures))} in all: " + " and ".join(f"{_number(n)} {t.scope(n)}" for n, t in zip(figures, tellers, strict=True)) + ".", int(sum(figures))
    one = tellers[0].fields.get(plan.sides[0].measure)
    said = [f"{measured(one, n)} in your {t.scope()}" if one else f"{_number(n)} {t.scope(n)}" for n, t in zip(figures, tellers, strict=True)]
    if figures[0] == figures[1]:
        return f"The same: {said[0]} and {said[1]}.", figures[0]
    lead = 0 if (figures[0] > figures[1]) == plan.down else 1
    more, by, of = "more" if plan.down else "fewer", "", f"{one.called[0]} in your " if one else ""
    if not one:
        by = f" That is {_number(abs(figures[0] - figures[1]))} {more}."
    return f"{more.capitalize()} {of}{tellers[lead].scope()}: {said[lead]}, against {said[1 - lead]}.{by}", figures[lead]


def _the_bigger(plan: Plan, tellers: list[_Teller]) -> str:
    """Two things by name, each with its own size."""
    fields = [t.fields[side.tells[0]] for t, side in zip(tellers, plan.sides, strict=True)]
    sizes = [size_of(t.found.rows[0].get(f.key)) or 0 for t, f in zip(tellers, fields, strict=True)]
    names, said = [t.name(t.found.rows[0]) for t in tellers], [measured(f, n) for f, n in zip(fields, sizes, strict=True)]
    if sizes[0] == sizes[1]:
        return f"They are the same: {names[0]} and {names[1]} are both {said[0]}."
    end = _ENDS.get(fields[0].key, ("biggest", "smallest"))[0 if plan.down else 1]
    word = {"longest": "longer", "shortest": "shorter", "smallest": "smaller"}.get(end, "bigger")
    lead = 0 if (sizes[0] > sizes[1]) == plan.down else 1
    what = tellers[0].kind.one if plan.sides[0].kind == plan.sides[1].kind else "one"
    return f"{names[lead]} is the {word} {what}: {said[lead]} against {_number(sizes[1 - lead])} in {names[1 - lead]}." if fields[0].type == "number" else f"{names[lead]} is the {word} {what}: {said[lead]} against {said[1 - lead]} for {names[1 - lead]}."


# --- the question in full words, which the reader reads back
def question(plan: Plan, book: Book) -> str:
    """The plan as a question of its own, so a follow-on can be read after it with nothing kept in between."""
    if plan.sides:
        teller = [_Teller(Found(side), book, False) for side in plan.sides]
        if plan.agg == "both":
            return "How many " + " and ".join(t.scope() for t in teller)
        if any(side.agg == "tell" for side in plan.sides):
            return "Which is longer, " + " or ".join(str(run(side, book).rows[0]["_title"]) for side in plan.sides)
        return ("More " if plan.down else "Fewer ") + " or ".join(t.scope() for t in teller)
    teller = _Teller(Found(plan), book, False)
    if plan.agg == "tell":
        return _asked_of_one(plan, teller)
    out = _asked_sorted(plan, teller) if plan.sort else _asked_plain(plan, teller)
    return out[:1].upper() + out[1:]


def _asked_of_one(plan: Plan, teller: _Teller) -> str:
    title = run(plan, teller.book).rows[0]["_title"]
    if not plan.tells:
        return f"Details of the {title} {teller.noun(1)}"
    if plan.tells == ("late",):
        return f"Is {title} overdue"
    one = teller.fields[plan.tells[0]]
    if one.key == "created_at":
        return f"When was the {title} {teller.noun(1)} {teller.kind_verb()}"
    return f"Is {title} {one.called[0]}" if one.type == "flag" else f"What is the {one.called[0]} of the {title} {teller.noun(1)}"


def _asked_plain(plan: Plan, teller: _Teller) -> str:
    one = teller.fields.get(plan.measure)
    measure = one.called[0] if one else ""
    number = "number of " if one and one.type == "names" else ""
    out = {"count": "How many ", "days": "How many days have I made ", "sum": f"Total {measure} in ", "average": f"Average {number}{measure} of ", "median": f"Median {measure} of "}.get(plan.agg, "List ") + teller.scope()
    if plan.group == "each":
        return f"{out} for each {teller.noun(1)}"
    return f"{out} by {plan.group.partition(':')[0] if ':' in plan.group else teller.fields[plan.group].called[0]}" if plan.group else out


def _of_how_many(plan: Plan) -> int:
    """ "Longest note" is one, and "longest notes" a few of them."""
    return 1 if plan.limit == 1 and plan.sort in _ENDS and not plan.group else 2


def _asked_sorted(plan: Plan, teller: _Teller) -> str:
    scope, most = teller.scope(_of_how_many(plan)), "most" if plan.down else "fewest"
    if plan.group:
        place = plan.group.partition(":")[0]
        if plan.limit != 1 or plan.group == "each":
            return f"{_asked_plain(plan, teller)}, {'top' if plan.down else 'bottom'} {plan.limit}"
        return f"Which {teller.fields[place].called[0] if place in teller.fields else place} has the {most} {scope}"
    whole = {"_title": f"{_asked_plain(plan, teller)} in alphabetical order", "next_birthday": "Whose birthday is next" if plan.limit == 1 else "Birthdays coming up", "due_at": f"Next {scope}", "target_date": f"Next {scope}"}
    if plan.sort in whole:
        return whole[plan.sort]
    n = f"{plan.limit} " if plan.limit and plan.limit > 1 else ("", "second ", "third ", "fourth ", "fifth ")[plan.skip]
    if plan.sort in _ENDS:
        return f"{n}{_ENDS[plan.sort][0 if plan.down else 1]} {scope}"
    return f"{n}{scope} with the {most} {teller.fields[plan.sort].called[0]}"


def _next(plan: Plan, found: Found, book: Book) -> list[str]:
    """Up to three questions that go on from this one, each one this reader answers."""
    if plan.sides or plan.agg == "tell" or plan.group and found.total:
        return []
    return _further(plan, found, book) if found.total else _wider(plan, book)


def _further(plan: Plan, found: Found, book: Book) -> list[str]:
    out = ["List them"] if plan.agg in ("count", "sum", "average", "median") else []
    if "category" in book.fields(plan.kind) and not any(c.key == "category" for c in plan.conds) and found.total > 2:
        out.append("By category")
    if plan.kind in ("tag", "category") and not plan.conds:
        out.append(f"Show notes per {KINDS[plan.kind].one}")
    size = KINDS[plan.kind].size
    if size and size != "notes" and not plan.sort and found.total > 1:
        out.append(f"Which is the {'longest' if _ENDS.get(size, ('',))[0] == 'longest' else 'biggest'}?")
    return out


def _wider(plan: Plan, book: Book) -> list[str]:
    """Nothing met all of it: what there is with the last thing asked left out."""
    for i in range(len(plan.conds) - 1, -1, -1):
        wider = replace(plan, conds=plan.conds[:i] + plan.conds[i + 1:], agg="", sort="", limit=None, group="", tells=())
        if plan.conds[i].op != "false" and kept(wider, book):
            return [question(wider, book)]
    return []


def say(plan: Plan, book: Book) -> Said:
    if plan.sides:
        told = [_against(plan, book, linked) for linked in (True, False)]
        return Said(told[0][0], told[1][0], plan, told[0][1])
    found = run(plan, book)
    (text, value), (plain, _) = (_Teller(found, book, linked).say() for linked in (True, False))
    facts = [{"label": name or "None", "count": n, "opens": None} for name, n, _ in found.groups[:12]]
    return Said(text, plain, plan, value, facts, _next(plan, found, book), found)


def things(said: Said, book: Book) -> list[dict]:
    """Each thing a list names, as a row that opens it: its name, what is said of it, and what it is (`openThing`)."""
    if said.found is None or said.plan.agg or said.plan.group or len(said.found.rows) < 2 or said.plan.kind == "category":
        return []
    teller = _Teller(said.found, book, False)
    kind = said.plan.kind
    if kind == "link":
        return [{"title": teller.name(row), "side": ", ".join(teller.cells(row)), "id": row["source_entry_id"], "kind": "note"} for row in said.found.rows[:LISTED]]
    return [{"title": teller.name(row), "side": ", ".join(teller.cells(row)), "id": row.get("id", row["_title"]), "kind": "image" if "/image/" in row["_open"] else "map" if row.get("map") else kind}
            for row in said.found.rows[:LISTED]]


# --- not understood
def _some(names: list[str], most: int = 6) -> str:
    shown = names[:most]
    return realise.join_items([*shown, *([f"{len(names) - most} more"] if len(names) > most else [])])


def _mentions(word: str, book: Book) -> str:
    """"3 notes mention", or nothing where none does."""
    n = len(kept(Plan("note", conds=(Cond("", "says", word, f"that mention {word}"),)), book))
    return f"{_number(n)} note{' mentions' if n == 1 else 's mention'}" if n else ""


def _no_such_value(said: str, kind: str, key: str, book: Book) -> str:
    from tessellate.ai import question_noise

    one = book.fields(kind)[key]
    held = Counter(v for r in book.rows(kind) for v in (r[key] if isinstance(r.get(key), list) else [r.get(key)]) if v)
    names = [name for name, _ in held.most_common()]
    listed = one.type == "names"
    what = one.called[0].removesuffix("s") if listed else one.called[0]
    lead = f"No {what} here is called \u201c{said}\u201d."
    if near := question_noise.nearest(said, {n.lower() for n in names}, english=False):
        return f"{lead} The nearest is \u201c{book.values(kind, key)[near]}\u201d."
    if also := _mentions(said, book):
        lead += f" {also} it."
    return f"{lead} Your {one.called[0] if listed else realise.plural_of(what)} are {_some(names)}." if names else lead


def miss(unread: Unread, book: Book) -> str:
    """What was not there or not understood, and the nearest thing that can be answered."""
    said = " ".join(unread.words)
    if unread.why == "value" and unread.plan is not None:
        return _no_such_value(said, unread.plan.kind, unread.key, book)
    if unread.why == "kind":
        word = f"\u201c{said.removesuffix('s')}\u201d"
        also = _mentions(said.removesuffix("s"), book)
        kinds = realise.join_items([k.many for k in KINDS.values()])
        return f"\u201c{said.capitalize()}\u201d are not kept as a kind of their own here. {f'{also} {word}.' if also else f'No note mentions {word} either.'} I can count and list {kinds}."
    kind = KINDS[unread.plan.kind if unread.plan else "note"]
    own = [f.called[0] for f in book.fields(kind.key).values() if f.called[0] not in ("title", "name")]
    return f"Your {kind.many} have no \u201c{said}\u201d to go by. I can sort, count or filter {kind.many} by {_some(list(dict.fromkeys(own)), 9)}."
