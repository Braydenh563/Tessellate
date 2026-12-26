"""What a `query_run.Found` is in words: the figure first, what was understood ("12 notes with no tag, newest first"),
and the things themselves, each with what was asked about it. No model; every figure is one the plan measured (L-chat-3660)."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time

from tessellate.ai import clock_words, realise, recognise_repeats
from tessellate.ai.query_kinds import KINDS, Book, Field
from tessellate.ai.query_read import Cond, Plan, Unread
from tessellate.ai.query_run import Found, kept, met, run, size_of
from tessellate.ai.stats_phrase import size as bytes_said

#: How many things one answer names; the rest are counted.
LISTED = 25
#: What each field is called when a thing leads or trails by it: (most, least).
_ENDS = {"words": ("longest", "shortest"), "duration_ms": ("longest", "shortest"), "messages": ("longest", "shortest"), "size": ("biggest", "smallest"), "size_bytes": ("biggest", "smallest"),
         "created_at": ("newest", "oldest"), "notes": ("most used", "least used"), "links": ("most linked", "least linked"), "access_count": ("most opened", "least opened")}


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
    many = one.called[0]
    return many if n != 1 or not many.endswith("s") else {"things on it": "thing on it", "steps done": "step done", "tasks left": "task left", "steps left": "step left"}.get(many, many[:-1])


def _cell(row: dict, one: Field, today: date, *, counts: bool = False) -> str:
    """The field as a list says it beside a name, "" where there is nothing to say."""
    value = row.get(one.key)
    if value in (None, "", []) or one.type == "dates" or one.key == "priority" and value == "normal":
        return ""
    if one.key == "birthday":
        return _birthday(str(value))
    if one.key == "recurring":
        return recognise_repeats.rule_words(str(value))
    if one.type == "date":
        lead = {"due_at": "due ", "target_date": "due ", "done_at": "finished ", "updated_at": "changed ", "last_opened_at": "last opened ", "last_used": "last used "}.get(one.key, "")
        return lead + _day(value, today, clock=one.key == "due_at")
    if one.type == "names":
        return f"{len(value)} {_noun(one, len(value))}" if counts or one.key in ("notes", "links", "steps", "cards", "files") else ", ".join(map(str, value))
    if one.type == "flag":
        return one.called[0] if value else ""
    if one.number:
        return measured(one, float(value))
    return f"{value} priority" if one.key == "priority" else f"in {value}" if one.key == "note" else str(value)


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
        keys = list(dict.fromkeys([*([self.plan.sort] if self.plan.sort else []), *(c.key for c in self.plan.conds if c.op in ("over", "under", "least", "most", "exactly", "within", "late", "ahead", "month", "has", "any")), *self.plan.tells, *self.kind.shows]))
        cells = []
        for key in keys[: 3 + len(self.plan.tells)]:
            if key in self.fields and (said := _cell(row, self.fields[key], self.today, counts=key == self.plan.sort)):
                cells.append(said)
        return list(dict.fromkeys(cells))

    def noun(self, n: float, plan: Plan | None = None) -> str:
        plan = plan or self.plan
        kind = KINDS[plan.kind]
        one, many = (plan.part.one, plan.part.many) if plan.part else (kind.one, kind.many)
        return one if n == 1 else many

    def scope(self, n: float = 2, plan: Plan | None = None, *, but: Cond | None = None) -> str:
        """"open reminders due next week": the rows as they were asked for."""
        plan = plan or self.plan
        first = [c.said for c in plan.conds if c.first and c is not but]
        after = [c.said for c in plan.conds if not c.first and c.said and c is not but]
        out = " ".join([*first, self.noun(n, plan), realise.join_items(after) if len(after) > 2 else " and ".join(after)]).strip()
        return re.sub(r"\bthat (mention|start|end|do|repeat)\b", lambda m: f"that {'does' if m[1] == 'do' else m[1] + 's'}", out).replace("after they were due", "after it was due").replace("nothing in them", "nothing in it") if n == 1 else out

    # -- answers
    def say(self) -> tuple[str, float | None]:
        plan = self.plan
        if plan.agg == "tell":
            return self.told(), None
        if not self.found.total and plan.agg not in ("sum",):
            return self.nothing(), 0
        if plan.group:
            return self.groups(), None
        if plan.agg == "days":
            days = self.found.value or 0
            return f"On {_number(days)} {'day' if days == 1 else 'days'}, with {_number(self.found.total)} {self.scope(self.found.total)}.", days
        if plan.agg == "count":
            return self.count(), self.found.value
        if plan.agg in ("sum", "average", "median"):
            return self.figure(), self.found.value
        if plan.sort and plan.limit == 1:
            return self.end(), None
        return self.listing(), self.found.total

    def count(self) -> str:
        n = int(self.found.value or 0)
        #: A code file is kept as a document and is not what a person means by one: each is counted by its own name.
        code = sum(bool(r.get("code")) for r in self.found.rows) if self.plan.kind == "document" and not self.plan.part else 0
        if 0 < code < n and not any(c.key == "file_type" for c in self.plan.conds):
            scripts = KINDS["document"].parts[0]
            return f"You have {self.scope(n).replace(self.noun(n), f'{_number(n - code)} {self.noun(n - code)} and {_number(code)} {scripts.one if code == 1 else scripts.many}', 1)}."
        lead = f"You have {_number(n)} {self.scope(n)}."
        if self.plan.kind in ("reminder", "goal") and not any(c.key in ("done", "done_at") or c.op == "late" for c in self.plan.conds):
            still = sum(not r.get("done") for r in self.found.rows)
            lead += f" {_number(still)} {'is' if still == 1 else 'are'} open and {_number(n - still)} finished." if 0 < still < n else ""
        elif self.plan.kind != "reminder" and self.plan.conds and n:
            some = self.found.rows[:3]
            named = realise.join_items([self.name(r) for r in some])
            lead += f" {'It is' if n == 1 else 'They are' if n <= 3 else 'The newest are' if self.plan.kind == 'note' else 'Among them are'} {named}."
        elif self.plan.kind == "board" and not self.plan.part and (maps := sum(bool(r.get("map")) for r in self.found.rows)) and maps < n:
            lead += f" {_number(maps)} of them {'is a mind map' if maps == 1 else 'are mind maps'}."
        return lead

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
        if one.key == "links":
            return f"There {'is' if value == 1 else 'are'} {_number(value)} {'link' if value == 1 else 'links'} between your {where}." if not self.plan.conds else f"{_number(value)} links on your {_number(n)} {where}."
        if one.key == "access_count":
            return f"{_number(value)} times in all, across {_number(n)} {where}."
        return f"{measured(one, value)} in all, across {_number(n)} {where}."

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
        one = self.fields[self.plan.sort]
        n, (most, least) = self.plan.skip, _ENDS.get(one.key, ("", ""))
        nth = {0: "", 1: "second ", 2: "third ", 3: "fourth ", 4: "fifth "}.get(n, "")
        due = one.key in ("due_at", "target_date")
        said = most if self.plan.down else least
        if due:
            scope = f"next {self.scope(1, but=next((c for c in self.plan.conds if c.op == 'ahead'), None))}" if not any(c.op == "late" for c in self.plan.conds) else f"most {self.scope(1)}"
        elif said:
            scope = f"{nth}{said} {self.scope(1)}"
        else:
            scope = f"{self.scope(1)} with the {nth}{'most' if self.plan.down else 'fewest'} {one.called[0]}"
        ties = f" It is level with {_number(self.found.level)} other{'' if self.found.level == 1 else 's'}." if self.found.level else ""
        since = self.ago(row.get(one.key)) if one.key in ("created_at", "updated_at", "last_opened_at") else ""
        first, *rest = self.cells(row) or [""]
        if since and "ago" in self.plan.tells:
            return f"It has been{since.strip(' ()').removesuffix(' ago').join((' ', ''))}. Your {scope} is {', '.join(s for s in (self.name(row), first, *rest) if s)}."
        return f"Your {scope} is {', '.join(s for s in (self.name(row), first + since, *rest) if s)}.{ties}"

    def listing(self) -> str:
        total, rows, plan = self.found.total, self.found.rows[:LISTED], self.plan
        order = self.order()
        if plan.limit and len(rows) < total:
            lead = f"Your {realise.count_word(len(rows))} {_ENDS.get(plan.sort, ('top', 'bottom'))[0 if plan.down else 1]} {self.scope(len(rows))}"
        else:
            lead = f"You have {_number(total)} {self.scope(total)}{order if total > 1 else ''}"
            if total > len(rows):
                lead += f". Here are the first {len(rows)}"
        if plan.asks_any and not (plan.sort or plan.limit):
            lead = f"Yes, {lead[:1].lower()}{lead[1:]}"
            if total == 1:
                return f"Yes, one: {self.line(rows[0])}."
        if total == 1:
            return f"You have one {self.scope(1)}: {self.line(rows[0])}."
        return f"{lead}:\n\n" + "\n".join(f"- {self.line(r)}" for r in rows)

    def order(self) -> str:
        plan = self.plan
        if plan.sort:
            pair = {"words": ("longest first", "shortest first"), "created_at": ("newest first", "oldest first"), "_title": ("Z to A", "A to Z")}.get(plan.sort, ("most first", "fewest first"))
            return f", {pair[0 if plan.down else 1]}"
        if any(c.key == "done" and c.op == "true" for c in plan.conds):
            return ", latest first"
        return {"reminder": ", soonest first", "goal": "", "tag": ", most used first", "category": ", biggest first", "contact": "", "space": ""}.get(plan.kind, ", newest first")

    def groups(self) -> str:
        plan, groups = self.plan, self.found.groups
        grain, _, key = plan.group.rpartition(":")
        by = grain or ("each one" if plan.group == "each" else self.fields[key].called[0].removesuffix("s"))
        one = self.fields.get(plan.measure)
        what = f"{one.called[0].capitalize()} in your {self.scope()}" if one else f"Your {self.scope()}"
        if plan.agg == "average" and one:
            what = f"Average {one.called[0]} of your {self.scope()}"
        none = f"No {by}"
        if groups and not any(name for name, *_ in groups):
            return f"None of your {self.scope()} {'has' if self.found.total == 1 else 'have'} a {by}."
        shown = groups[:LISTED * 2]
        lines = [f"- {name or none}: {measured(one, n) if one.type in ('bytes', 'ms') else _number(n)}" if one else f"- {name or none} ({_number(n)})" for name, n, _ in shown]
        if len(groups) > len(shown):
            lines.append(f"- and {_number(len(groups) - len(shown))} more")
        order = "" if grain and not plan.sort else ", " + ("fewest first" if plan.sort and not plan.down else "most first")
        lead = f"{what} by {by}{order}:" if plan.group != "each" else f"{one.called[0].capitalize() if one else 'Things'} on each of your {self.scope()}, most first:"
        if plan.limit == 1 and groups and not grain and not one:
            name, n, _ = groups[0]
            level = [g for g in self.level_groups() if g != name]
            same = f" So {'does' if len(level) == 1 else 'do'} {_some(level)}." if level else ""
            return f"{name} has the {'most' if plan.down else 'fewest'} {self.noun(2)}: {_number(n)}.{same}"
        if grain == "weekday" and plan.sort:
            return f"You make most {self.noun(2)} on a {groups[0][0]}: {_number(groups[0][1])} of {_number(self.found.total)}."
        if grain and plan.sort and plan.limit == 1 and groups and not one:
            return f"You made the {'most' if plan.down else 'fewest'} {self.noun(2)} {'in' if grain != 'day' else 'on'} {groups[0][0]}: {_number(groups[0][1])} of {_number(self.found.total)}."
        return f"{lead}\n\n" + "\n".join(lines)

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
            due = next(k for k in ("due_at", "target_date") if k in self.fields)
            if row.get("done"):
                return f"No, {self.name(row)} is finished."
            late = met(row, Cond(due, "late"), self.book.now)
            return f"{'Yes' if late else 'No'}, {self.name(row)} {'was' if late else 'is'} due {self.value(row, self.fields[due])}." if row.get(due) else f"No, {self.name(row)} has no due date."
        return " ".join(self.fact(row, self.fields[key]) for key in self.plan.tells)

    def value(self, row: dict, one: Field) -> str:
        value = row.get(one.key)
        if value in (None, "", [], False) or one.type == "dates" or one.key in ("title", "name") or one.key == "ocr_text" and len(str(value)) > 200:
            return ""
        if one.type == "names":
            return ", ".join(map(str, value))
        if one.type == "flag":
            return "yes"
        if one.type == "date":
            if one.key == "created_at" and self.plan.tells == ("created_at",) and isinstance(value, datetime):
                return realise.say_day(value.date(), self.today, weekday=True)
            return _day(value, self.today, clock=one.key in ("due_at", "end_at"))
        if one.key == "birthday":
            return _birthday(str(value))
        return measured(one, float(value)) if one.type in ("bytes", "ms") else _number(float(value)) if one.number else str(value)

    def fact(self, row: dict, one: Field) -> str:
        name, value, said = self.name(row), row.get(one.key), self.value(row, one)
        what = one.called[0]
        if one.type == "flag":
            return f"{'Yes' if value else 'No'}, {name} is {'' if value else 'not '}{what}."
        if self.plan.kind == "goal" and one.key in ("steps_done", "left") and row["steps"]:
            left = row["left"]
            return f"{name} has {_number(row['steps_done'])} of {_number(len(row['steps']))} steps done." + (f" Left to do: {'; '.join(left)}." if left else " Nothing is left to do.")
        if one.type == "names":
            if one.key in ("phone", "email", "address", "link"):
                return f"{name}'s {what} is {said}." if value else f"There is no {what} for {name}."
            if not value:
                return f"{name} has no {what}."
            verb = "is linked to" if one.key == "links" else "has"
            return f"{name} {verb} {_number(len(value))} {'note' if one.key == 'links' and len(value) == 1 else 'notes' if one.key == 'links' else _noun(one, len(value))}: {said}."
        if one.key == "done_at" and not value:
            return f"No, {name} is not finished."
        if value in (None, "") or one.key == "priority" and value == "normal":
            return f"{name} has no {what}." if one.key != "priority" else f"{name} is normal priority."
        if one.type == "date":
            verb = {"due_at": "is" if row.get("kind") == "event" else "is due", "target_date": "is due", "created_at": f"was {self.kind_verb()} on", "updated_at": "was last changed on", "done_at": "was finished on", "last_opened_at": "was last opened on", "opened_at": "was last opened on"}.get(one.key, f"has its {what} on")
            return f"{name} {verb} {said}."
        if one.type in ("ms",):
            return f"{name} is {said} long."
        if one.type == "bytes":
            return f"{name} is {said}."
        if one.key == "access_count":
            return f"You have opened {name} {said} time{'' if value == 1 else 's'}."
        if one.number:
            return f"{name} has {said} {_noun(one, float(value))}."
        if one.key == "note":
            return f"{name} is in the note {said}."
        if one.key in ("location", "category", "space", "folder", "group_name"):
            return f"{name} is {'at' if one.key == 'location' else 'in'} {said}."
        if one.key == "priority":
            return f"{name} is {said} priority."
        if one.key == "birthday":
            return f"{name}'s birthday is {said}."
        if one.key in ("mime", "file_type"):
            return f"{name} is {'an' if said[:1].lower() in 'aeiou' else 'a'} {said} file."
        return f"The {what} of {name} is {said.rstrip('.')}." if len(said) < 160 else f"The {what} of {name}: {said}"

    def kind_verb(self) -> str:
        return {"note": "written", "file": "attached", "recording": "recorded", "bookmark": "saved", "contact": "added", "chat": "started"}.get(self.plan.kind, "made")

    # -- nothing found
    def nothing(self) -> str:
        """No, and what there is instead: every one has it, or how many there are without the last thing asked."""
        plan = self.plan
        shut = replace(plan, conds=tuple(c for c in plan.conds if (c.key, c.op) != ("done", "false")), agg="", sort="", limit=None)
        if shut.conds != plan.conds and shut.conds and not any(c.op in ("late", "ahead") for c in plan.conds) and (rows := kept(shut, self.book)):
            named = realise.join_items([self.name(r) for r in rows[:5]])
            return f"None that {'is' if len(rows) == 1 else 'are'} open. {_number(len(rows))} finished {self.scope(len(rows), shut)}: {named}."
        lacks = [c for c in plan.conds if c.op == "lacks"]
        rest = replace(plan, conds=tuple(c for c in plan.conds if c not in lacks))
        if lacks and (n := len(kept(rest, self.book))):
            one = self.fields.get(lacks[0].key)
            thing = one.called[0] if one else "that"
            if one and one.key in ("note", "space"):
                return f"None. All your {self.scope(n, rest)} are {'on' if one.key == 'note' else 'in'} a {one.key}." if n > 1 else f"None. Your one {self.scope(1, rest)} is {'on' if one.key == 'note' else 'in'} a {one.key}."
            has = {"links": "a link", "files": "a file", "tags": "a tag", "messages": "messages in them" if n > 1 else "messages in it", "words": "words in them" if n > 1 else "words in it"}.get(one.key if one else "", f"{'an' if thing[0] in 'aeiou' else 'a'} {thing.removesuffix('s') if one and one.type == 'names' else thing}")
            return f"None. All your {self.scope(n, rest)} have {has}." if n > 1 else f"None. Your one {self.scope(1, rest)} has {has}."
        nots = [c for c in plan.conds if c.op == "not"]
        rest = replace(plan, conds=tuple(c for c in plan.conds if c not in nots))
        if len(nots) == 1 and (n := len(kept(rest, self.book))) > 1:
            return f"None. All your {self.scope(n, rest)} are {nots[0].said.removeprefix('not ')}."
        return f"No, you have no {self.scope(0)}." if plan.asks_any else f"You have no {self.scope(0)}."


# --- two sides
def _against(plan: Plan, book: Book, linked: bool) -> tuple[str, float | None]:
    tellers = [_Teller(run(side, book), book, linked) for side in plan.sides]
    if plan.agg == "both":
        figures = [int(t.found.value or 0) for t in tellers]
        return f"{_number(sum(figures))} in all: " + " and ".join(f"{_number(n)} {t.scope(n)}" for n, t in zip(figures, tellers, strict=True)) + ".", sum(figures)
    if all(side.agg == "tell" for side in plan.sides):
        fields = [t.fields[side.tells[0]] for t, side in zip(tellers, plan.sides, strict=True)]
        sizes = [size_of(t.found.rows[0].get(f.key)) or 0 for t, f in zip(tellers, fields, strict=True)]
        names, said = [t.name(t.found.rows[0]) for t in tellers], [measured(f, n) for f, n in zip(fields, sizes, strict=True)]
        most, least = _ENDS.get(fields[0].key, ("bigger", "smaller"))
        word = {"longest": "longer", "shortest": "shorter", "biggest": "bigger", "smallest": "smaller"}.get(most if plan.down else least, "bigger")
        if sizes[0] == sizes[1]:
            return f"They are the same: {names[0]} and {names[1]} are both {said[0]}.", None
        lead = 0 if (sizes[0] > sizes[1]) == plan.down else 1
        return f"{names[lead]} is {word}: {said[lead]}, against {said[1 - lead]} in {names[1 - lead]}." if fields[0].type != "bytes" else f"{names[lead]} is {word}: {said[lead]}, against {said[1 - lead]} for {names[1 - lead]}.", None
    figures = [t.found.value or 0 for t in tellers]
    one = tellers[0].fields.get(plan.sides[0].measure)
    said = [f"{measured(one, n)} in your {t.scope()}" if one else f"{_number(n)} {t.scope(n)}" for n, t in zip(figures, tellers, strict=True)]
    if figures[0] == figures[1]:
        return f"The same: {said[0]} and {said[1]}.", figures[0]
    lead = 0 if (figures[0] > figures[1]) == plan.down else 1
    by = f" That is {_number(abs(figures[0] - figures[1]))} {'more' if plan.down else 'fewer'}." if not one else ""
    of = f"{one.called[0]} in your " if one else ""
    return f"{'More' if plan.down else 'Fewer'} {of}{tellers[lead].scope()}: {said[lead]}, against {said[1 - lead]}.{by}", figures[lead]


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
        row = run(plan, book).rows[0]
        if plan.tells == ("late",):
            return f"Is {row['_title']} overdue"
        if plan.tells and book.fields(plan.kind)[plan.tells[0]].type == "flag":
            return f"Is {row['_title']} {book.fields(plan.kind)[plan.tells[0]].called[0]}"
        return (f"What is the {book.fields(plan.kind)[plan.tells[0]].called[0]} of the {row['_title']} {teller.noun(1)}" if plan.tells else f"Details of the {row['_title']} {teller.noun(1)}")
    scope, fields = teller.scope(), book.fields(plan.kind)
    measure = fields[plan.measure].called[0] if plan.measure in fields else ""
    lead = {"count": "How many ", "days": "How many days have I made ", "sum": f"Total {measure} in ", "average": f"Average {'number of ' if plan.measure in fields and fields[plan.measure].type == 'names' else ''}{measure} of ", "median": f"Median {measure} of "}.get(plan.agg, "List ")
    out = f"{lead}{scope}"
    if plan.group:
        grain = plan.group.partition(":")[0] if ":" in plan.group else ""
        out += f" by {grain or fields[plan.group].called[0]}" if plan.group != "each" else f" for each {teller.noun(1)}"
    if plan.sort:
        ends = _ENDS.get(plan.sort)
        n = f"{plan.limit} " if plan.limit and plan.limit > 1 else {1: "second ", 2: "third ", 3: "fourth ", 4: "fifth "}.get(plan.skip, "")
        if plan.group:
            grain = plan.group.partition(":")[0]
            most = "most" if plan.down else "fewest"
            return f"{out}, {'top' if plan.down else 'bottom'} {plan.limit}" if plan.limit != 1 or plan.group == "each" else f"Which {fields[grain].called[0] if grain in fields else grain} has the {most} {scope}"
        if plan.sort in ("_title", "next_birthday"):
            return f"{out} in alphabetical order" if plan.sort == "_title" else "Whose birthday is next"
        if plan.sort in ("due_at", "target_date"):
            return f"Next {scope}"
        out = f"{n}{ends[0 if plan.down else 1]} {scope}" if ends else f"{n}{scope} with the {'most' if plan.down else 'fewest'} {fields[plan.sort].called[0]}"
    return out[:1].upper() + out[1:]


def _next(plan: Plan, found: Found, book: Book) -> list[str]:
    """Up to three questions that go on from this one, each one this reader answers."""
    if plan.sides or plan.agg == "tell":
        return []
    out = []
    kind = KINDS[plan.kind]
    if not found.total:
        #: Nothing met all of it: what there is with the last thing asked left out.
        for i in range(len(plan.conds) - 1, -1, -1):
            wider = replace(plan, conds=plan.conds[:i] + plan.conds[i + 1:], agg="", sort="", limit=None, group="", tells=())
            if plan.conds[i].op != "false" and kept(wider, book):
                return [question(wider, book)]
    if plan.agg in ("count", "sum", "average", "median") and not plan.group and found.total:
        out.append("List them")
    if not plan.group and "category" in book.fields(plan.kind) and not any(c.key == "category" for c in plan.conds) and found.total > 2:
        out.append("By category")
    if kind.size and not plan.sort and found.total > 1 and not plan.group and kind.size != "notes":
        out.append("Which is the longest?" if _ENDS.get(kind.size, ("",))[0] == "longest" else "Which is the biggest?")
    return out[:3]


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


def miss(unread: Unread, book: Book) -> str:
    """What was not there or not understood, and the nearest thing that can be answered."""
    from tessellate.ai import question_noise

    said = " ".join(unread.words)
    if unread.why == "value" and unread.plan is not None:
        one = book.fields(unread.plan.kind)[unread.key]
        held = Counter(v for r in book.rows(unread.plan.kind) for v in (r[unread.key] if isinstance(r.get(unread.key), list) else [r.get(unread.key)]) if v)
        names = [name for name, _ in held.most_common()]
        what = one.called[0].removesuffix("s") if one.type == "names" else one.called[0]
        near = question_noise.nearest(said, {n.lower() for n in names}, english=False)
        mentions = replace(Plan("note"), conds=(Cond("", "says", said, f"that mention {said}"),))
        n = len(kept(mentions, book))
        lead = f"No {what} here is called \u201c{said}\u201d."
        if near:
            return f"{lead} The nearest is \u201c{book.values(unread.plan.kind, unread.key)[near]}\u201d."
        also = f" {_number(n)} note{' mentions' if n == 1 else 's mention'} it." if n else ""
        many = one.called[0] if one.type == "names" else realise.plural_of(what)
        return f"{lead}{also}" + (f" Your {many} are {_some(names)}." if names else "")
    if unread.why == "kind":
        plan = replace(Plan("note"), conds=(Cond("", "says", said.removesuffix("s"), f"that mention {said}"),))
        n = len(kept(plan, book))
        also = f" {_number(n)} note{' mentions' if n == 1 else 's mention'} \u201c{said.removesuffix('s')}\u201d." if n else f" No note mentions \u201c{said.removesuffix('s')}\u201d either."
        kinds = realise.join_items([k.many for k in KINDS.values()])
        return f"\u201c{said.capitalize()}\u201d are not kept as a kind of their own here.{also} I can count and list {kinds}."
    kind = KINDS[unread.plan.kind if unread.plan else "note"]
    own = [f.called[0] for f in book.fields(kind.key).values() if f.called[0] not in ("title", "name")]
    return f"Your {kind.many} have no \u201c{said}\u201d to go by. I can sort, count or filter {kind.many} by {_some(list(dict.fromkeys(own)), 9)}."
