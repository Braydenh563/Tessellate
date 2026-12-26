"""One question about the notebook's counts, read strictly (owner, 2026-12-22: "improve and expand on ... the composer").

The box used to look for a phrase it knew and ignore the rest, so "how many notes did my doctor write" was answered with
every note there is. Here every word has to be read as something: a thing that is counted, what was done with it, a
stretch of days, a category, a tag, a word the notes say, a way of splitting a count, or the small words such questions
are made of. One word over, and the answer is `Miss`: what the box can count that is nearest, and no number.

Dates are `ai/recognise.py`'s and slips `ai/question_noise.py`'s, the chat's own readers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields, replace
from datetime import date, datetime, timedelta

from tessellate.ai import question_noise, recognise, stats_period
from tessellate.ai import stats_words as w
from tessellate.ai.stats_book import THINGS, Book, Narrow
from tessellate.ai.stats_group import CLOCKS, NAMES
from tessellate.ai.stats_period import Period
from tessellate.core.database import UNCATEGORISED

#: A stretch already read out of the sentence, so nothing before it runs on into what came after.
_CUT = " | "


@dataclass(frozen=True)
class Ask:
    """`op`: count, group, end (the most or least of a grouping), compare, average, share, streak, last, first, longest,
    why, summary, size, next, usage, unused. No period is the whole notebook."""

    things: tuple[str, ...] = ("notes",)
    op: str = "count"
    periods: tuple[Period, ...] = ()
    narrows: tuple[Narrow, ...] = (Narrow(),)
    by: str = ""
    per: str = ""
    least: bool = False
    since: bool = False  # "how long since", which leads with the days
    #: How it was put, not what it asks: a yes or no, "more" or "fewer", a list, a count said in so many words.
    yes_no: bool = field(default=False, compare=False)
    more: str = field(default="", compare=False)
    either: bool = field(default=False, compare=False)  # "June or July", which is owed one of the two
    listing: bool = field(default=False, compare=False)
    plain: bool = field(default=False, compare=False)

    @property
    def period(self) -> Period | None:
        return self.periods[0] if self.periods else None


@dataclass(frozen=True)
class Miss:
    """Why there is no number: `words` it could not read, or `why`: "ahead" (days to come), "tag" or "category" (none of
    that name), "amount" (of money, distance or time), "ranked" (which words, not how many), "alone" (a follow-on with nothing before it)."""

    why: str
    words: tuple[str, ...] = ()
    ask: Ask = Ask()


class _Refused(Exception):
    def __init__(self, why: str, *words: str):
        super().__init__(why)
        self.miss = Miss(why, tuple(words))


def _cleaned(question: str, known: frozenset[str]) -> str:
    text = question.lower()
    for slip, said in (*w.LONG, *w.SLIPS):
        text = slip.sub(said, text)
    text = question_noise.repair(question_noise.tidy(text), known=known).lower()
    for slip, said in (*w.LONG, *w.SLIPS):
        text = slip.sub(said, text)
    return " ".join(re.sub(r"[?!;:.,\"“”()]+(?=\s|$)|(?<!\S)[\"“”(]+", " ", text).split())


def asks_a_number(question: str) -> bool:
    """Whether any word of it asks for a number, told with no look at the notebook: Chat asks this of every question,
    and reading every note's words for "what do I know about running" was 150 ms at 4,000 notes."""
    text = _cleaned(question, _KNOWN)
    return any(pattern.search(text) for pattern in (w.HOW_MANY, w.COMPARE, w.AVERAGE, w.PER_NOTE, w.SHARE, w.STREAK, w.LAST, w.END, w.LONGEST, w.SIZE, w.WHY_OF))


#: "how many minutes are there in a day" is a fact of the clock, not a count of minutes recorded.
_UNIT_SUM = re.compile(r"^\s*how many (?:seconds|minutes|hours|days|weeks|months) (?:are |is )?(?:there )?in (?:a|an|one|\d+)(?: and a half| half)? (?:second|minute|hour|day|week|fortnight|month|year|decade|century)s?(?: and a half)?\W*$", re.I)


def read(question: str, book: Book, now: datetime, first_day: int = 0, before: Ask | None = None) -> Ask | Miss | None:
    """The question as an `Ask`; a `Miss` when it is about counts but not one this can answer; None when it is no
    question about counts at all."""
    if w.QUOTED.search(question) or _UNIT_SUM.match(question):
        return None
    reader = _Reader(question, book, now, first_day, before)
    try:
        return reader.ask()
    except _Refused as no:
        return no.miss if no.miss.why != "words" or reader.counting() else None


class _Reader:
    def __init__(self, question: str, book: Book, now: datetime, first_day: int, before: Ask | None):
        self.book, self.now, self.today, self.first_day, self.before = book, now, now.date(), first_day, before
        self.typed = question
        self.said: dict = {}  # the fields of `Ask` this question speaks of
        self.periods: list[Period] = []
        self.narrow: dict[str, list] = {}
        self.names = _names(book)
        self.text = self._clean(question)
        self.follow = self.linked = False
        self.lead = ""

    # --- the sentence, and taking words out of it ---

    def _clean(self, question: str) -> str:
        return _cleaned(question, frozenset(word for name in self.names for word in name.split()) | _KNOWN)

    def take(self, pattern: re.Pattern[str]) -> re.Match[str] | None:
        found = pattern.search(self.text)
        if found:
            self.cut(found.start(), found.end())
        return found

    def cut(self, start: int, end: int) -> None:
        self.text = f"{self.text[:start].rstrip()}{_CUT}{self.text[end:].lstrip()}"

    def counting(self) -> bool:
        """Whether the question was about counts at all: it said how many, named a thing, a stretch or a measure."""
        return bool(self.said.get("plain") or self.said.get("op") or self.said.get("things") or self.periods or self.narrow)

    # --- reading, in the order that keeps one reader's words from another's ---

    def _a_stretch_told(self) -> bool:
        """"What did I write yesterday", with nothing asked for but the days, is that stretch in figures."""
        rest = w.DOINGS.sub("", self.text).strip()
        days = [span for span in recognise.recognise(rest, now=self.now, tense="past") if span.kind in ("range", "date")] if rest else []
        if not days or re.sub(r"\b(?:in|on|over|during|for)\b", "", rest[: days[0].start] + rest[days[-1].end :]).strip():
            return False
        self.text = f"what happened {rest}"
        return True

    def ask(self) -> Ask | Miss | None:
        if w.UNTIL.search(self.text) or w.CHANGED.match(self.text) or w.ONE_BOARD.search(self.text) or w.OPINION.search(self.text) or w.HABIT.match(self.text) or w.DOINGS.search(self.text) and "how m" not in self.text and not self._a_stretch_told():
            return None
        self._opening()
        if self._whole():
            return self._made()
        self._measures()
        self._groupings()
        self._days()
        self._subject()
        self._things()
        if self._of_the_world():
            return None
        self._directions()
        self._leftover()
        return self._made()

    def _of_the_world(self) -> bool:
        """"When is the budget meeting", "is the trip in June": about what the notes say, not how many there are. "How
        many days since 1 October" is the calendar's."""
        if self.said.get("since") and self.periods and not (self.writing or "things" in self.said or self.narrow):
            return True
        return bool(w.OF_THE_WORLD.match(self.text)) and not self.said.get("op") and "things" not in self.said and not self.writing and not w.COMPARE.search(self.text)

    def _opening(self) -> None:
        found = w.FOLLOW.search(self.text)
        self.follow = bool(found)
        if found:
            self.text = self.text[found.end() :].strip()
        self.said["yes_no"] = bool(w.YES_NO.search(self.text))
        self.said["listing"] = bool(w.LISTING.search(self.text))
        self.said["plain"] = bool(w.HOW_MANY.search(self.text))
        self.amount = bool(w.AMOUNT.search(self.text))
        self.writing = bool(w.WRITING.search(self.text))
        self.times = bool(w.TIMES.search(self.text))
        if w.WHICH_WORDS.search(self.text):
            raise _Refused("ranked")

    def _whole(self) -> bool:
        """The questions that are a phrase of their own: "why?", what is used, a summary."""
        if self.before and w.WHY.search(self.text):
            self.said["op"], self.follow, self.text = "why", True, ""
            return True
        if w.WHY_OF.match(self.text):
            left = w.WHY_OF.sub(" ", self.text)
            self.said.update(op="why", plain=len(w.WHY_OF.findall(self.text)) > 1)  # "so little" is of a count
            self.text = left
            return False
        if self.take(w.NEXT):
            self.said.update(op="next", things=("reminders_open",))
            self._leftover()
            return True
        if self.take(w.UNUSED):
            self.said["op"] = "unused"
            return True
        if self.take(w.START):
            self.said["op"] = "first"
            return True
        if w.USAGE.search(self.text) and not re.search(r"\bnotes?\b|\bwords?\b", self.text):
            self.said["op"] = "unused" if self.take(w.NEVER) else "usage"
            self.take(w.USAGE)
            self._leftover(frozenset("use used using open opened favourite favorite most often least common".split()))
            return True
        summed = self.take(w.SUMMARY)
        if summed:
            self._summary("tell" in summed[0] or bool(w.WHOLE.search(self.text)))
        return bool(summed)

    def _summary(self, whole: bool) -> None:
        """Of the days said, or of this month; `whole` of the notebook, which has no month."""
        self.said["op"] = "summary"
        self._days()
        unit = self.take(w.MY_UNIT)
        if not self.periods and (unit or not whole):
            self.periods = [stats_period.named({"day": "week"}.get(unit[1], unit[1]) if unit else "month", self.today, self.first_day)]
        self.take(re.compile(r"\b(?:notes?|notebook|writing|statistics|stats|going|go)\b"))
        self._leftover()

    def _measures(self) -> None:
        for op, pattern in (("streak", w.STREAK), ("last", w.LAST), ("first", w.FIRST), ("longest", w.LONGEST), ("share", w.SHARE), ("size", w.SIZE)):
            found = self.take(pattern)
            if found:
                self.said["op"] = op
                self.said["since"] = op == "last" and bool(found["since"])
                self.said["least"] = op == "longest" and found[1] == "shortest"
                self.linked = op == "longest" and "linked" in found[1] or op == "longest" and "connected" in found[1]
                break
        if self.said.get("op") == "size":
            self.take(re.compile(r"\b(?:do|did|have) i use[d]?\b"))
        if self.said.get("op") == "streak":
            self.take(re.compile(r"\b(?:longest|best|biggest|record)\b"))
            self.said["per"] = "current" if self.take(re.compile(r"\bcurrent\b|\bon a(?= \|)")) else ""
        if "op" not in self.said:
            self._averages()

    def _averages(self) -> None:
        often = "how often" in self.text or "how frequently" in self.text
        average = self.take(w.AVERAGE)
        if self.take(w.PER_NOTE):
            self.said.update(op="average", per="note")
        elif average or (self.said["plain"] and w.A_UNIT.search(self.text)):
            unit = self.take(w.A_UNIT)
            self.said.update(op="average", per=unit[1] if unit else "week" if often else "note")

    def _groupings(self) -> None:
        by = self.take(w.BY) or self.take(w.WHICH)
        if by:
            self.said.update(op=self.said.get("op", "group"), by=_unit(by))
        elif w.WHO.search(self.text):
            self.said.update(op="group", by="person")
        end = w.END.search(self.text)
        if not end or self.said.get("op") in ("last", "first", "longest", "average", "streak", "share"):
            return
        named = None if self.said.get("by") else w.END_OF.match(self.text, end.end())
        self.cut(end.start(), named.end() if named else end.end())
        self.said.update(op="end", least=bool(end["least"]))
        if named:
            self.said["by"] = _unit(named)
        if not self.said.get("by"):
            self.said["by"] = "tag" if re.search(r"\babout\b", self.text) else "weekday" if w.WHEN_MOST.match(self.text) else ""
        #: "Which day do I write most" is a habit, a day of the week; "my busiest day in June" is one day.
        if self.said["by"] == "day" and re.search(r"\bdo i\b|\bam i\b", self.text):
            self.said["by"] = "weekday"

    # --- when ---

    def _days(self) -> None:
        self.text = w.MENTIONED.sub(r"\1\2", self.text)
        if self.before and (step := self.take(w.STEP)):
            self.follow = True
            self.periods.append(self._step_back(self.before.period, step[1] or step[2]))
        elif step := self.take(re.compile(r"\bprevious (day|week|month|year)\b")):
            self.periods.append(stats_period.unit_before(stats_period.named(step[1], self.today, self.first_day)))
        last_too = self.take(w.NOW_AND_LAST)
        self._recognised()
        self._hours()
        self._bare_dates()
        if self.take(w.LATELY):
            self.periods.append(stats_period.of_days(stats_period.date.fromordinal(self.today.toordinal() - 30), self.today, self.today, self.first_day))
        if self.take(w.ALL_TIME) and not self.periods and not self.narrow:
            self.said["all"] = True
        #: "This week, what did I write this week": the same days said twice are one stretch.
        self.periods = list({(one.first, one.last): one for one in self.periods}.values())
        if last_too and self.periods:
            self.periods.append(stats_period.unit_before(self.periods[0]))

    def _step_back(self, period: Period | None, unit: str | None) -> Period:
        """"And the month before?": the one before the days of the question before it."""
        back = stats_period.unit_before(period) if period else None
        if back is None:
            raise _Refused("alone")
        if unit in ("month", "year") and period.grain not in (unit, "day", ""):
            return stats_period.named(unit, period.first, self.first_day).before()
        return back

    def _bare_dates(self) -> None:
        """A month or a year said with no "in" ("June", "2025")."""
        for pattern in (w.BARE_MONTH, w.BARE_YEAR):
            for found in list(pattern.finditer(self.text)):
                if not w.AFTER_SUBJECT.search(self.text[: found.start()]) and (found[0] != "may" or self._month_place(found)):
                    self._add(recognise.recognise(f"in {found[0]}", now=self.now, tense="past"))
                    self.text = self.text.replace(found[0], "|", 1)

    def _month_place(self, found: re.Match[str]) -> bool:
        """"may" is the month beside another month or a word that sets two side by side, and a verb elsewhere."""
        around = f"{self.text[: found.start()][-12:]} {self.text[found.end() :][:9]}"
        return bool(self.periods or w.BARE_MONTH.search(self.text.replace("may", "")) or re.search(r"compare|\bvs\b|\bin\b|\bthan\b", around))

    def _recognised(self) -> None:
        held, spans = "", recognise.recognise(self.text, now=self.now, tense="past")
        at = 0
        for span in sorted(spans, key=lambda s: s.start):
            if span.start < at or span.kind not in ("range", "date", "datetime", "recurrence") or w.AFTER_SUBJECT.search(self.text[: span.start]):
                continue
            side = w.SIDE.search(self.text[: span.start]) if span.kind in ("date", "datetime") else None
            on = w.ONWARD.search(self.text[span.end :]) if side and side[1] == "from" else None
            if self._add([span], ("" if side[1] == "from" and not on else side[1]) if side else ""):
                held += self.text[at : side.start() if side else span.start].rstrip() + _CUT
                at = span.end + (on.end() if on else 0)
        self.text = held + self.text[at:]

    def _add(self, spans: list, side: str = "") -> bool:
        """The spans' days, kept; False when there was nothing to count by in them (an hour, "every other day").
        `side` is the word before a single day that makes it one end of a stretch."""
        for span in spans:
            if span.kind == "recurrence":
                days = re.search(r"FREQ=WEEKLY;BYDAY=([A-Z,]+)$", str(span.value))
                if not days:
                    return False
                self._narrowed("weekdays", tuple(sorted("MO TU WE TH FR SA SU".split().index(day) for day in days[1].split(","))))
                continue
            if span.kind == "range":
                first, last, grain = span.value
            else:
                first = span.value.date() if isinstance(span.value, datetime) else span.value
                grain = "day"
                part = w.PART.search(span.text)
                if part:
                    self._narrowed("hours", w.DAY_PARTS[part[1]])
                first, last = _from_side(first, side, self.today)
            self.periods.append(self._period(first, last, grain))
        return bool(spans)

    def _period(self, first: date, last: date, grain: str) -> Period:
        due = re.search(r"\bdue\b|\bfall", self.text)
        if first > self.today or due and last > self.today:
            if not due:
                raise _Refused("ahead")
            return stats_period.ahead(first, last, self.first_day)
        return stats_period.of_span(first, last, grain, self.today, self.first_day)

    def _hours(self) -> None:
        for found in list(w.WEEKEND.finditer(self.text)):
            self._narrowed("weekdays", (5, 6) if found[1].startswith("weekend") else (0, 1, 2, 3, 4))
        self.text = w.WEEKEND.sub("|", self.text)
        for found in list(w.PART.finditer(self.text)):
            self._narrowed("hours", w.DAY_PARTS[found[1]])
        self.text = w.PART.sub("|", self.text)
        between = self.take(w.BETWEEN)
        if between:
            self._narrowed("hours", tuple(range(int(between[1]), int(between[2]) or 24)))
        clock = self.take(w.CLOCK)
        if clock:
            side = clock[1] or clock[4]
            hour = 12 if clock[5] else int(clock[2]) % (12 if clock[3] else 25) + (12 if clock[3] == "pm" else 0)
            self._narrowed("hours", tuple(range(hour)) if side == "before" else tuple(range(hour, 24)))

    def _narrowed(self, name: str, value: object) -> None:
        self.narrow.setdefault(name, []).append(value)

    # --- what it is kept to ---

    def _worn(self) -> None:
        """"How many todo tags did I use": the notes with that one tag, whatever else its name means."""
        for tag in _tags(self.book) if self.said["plain"] else ():
            found = re.search(rf"(?<!\w){re.escape(tag.lower())} tags?\b", self.text)
            if found:
                self._narrowed("tag", tag)
                self.text = re.sub(r"\bused?\b", " ", f"{self.text[: found.start()]}notes{self.text[found.end() :]}")
                return

    def _subject(self) -> None:
        self._worn()
        while found := w.TAGGED.search(self.text):
            name, end = self._name_at(found.end(), "tag")
            if not name:
                raise _Refused("tag", self._first_words(found.end()))
            self._narrowed("tag", name)
            self.cut(found.start(), end)
            self._more_names("tag")
        if self.take(w.UNFILED):
            self._narrowed("category", UNCATEGORISED)
        self._quoted()
        while self._about():
            pass
        self._in_categories()
        self._bare_names()
        self._with()

    def _in_categories(self) -> None:
        for _ in range(4):
            found = w.IN_CATEGORY.search(self.text)
            name, end = self._name_at(found.end(), "category") if found else ("", 0)
            if name:
                self._narrowed("category", name)
                self.cut(found.start(), end)
            elif found and (said := self._first_words(found.end())) and said.split(" ")[0] not in w.FRAME | w.ENDS:
                raise _Refused("category", said)
            else:
                return

    def _quoted(self) -> None:
        """A word in quotes is one the notes say, unless it names a tag or a category."""
        for said in re.findall(r"[\"\u201c]([^\"\u201c\u201d]+)[\"\u201d]", self.typed):
            at = re.escape(" ".join(said.lower().split()))
            if not re.search(rf"\b(?:tag|tagged|category|folder|called|named)(?: as| with)? {at}(?!\w)", self.text):
                found = self.take(re.compile(rf"\b(?:(?:that |which )?(?:with|have|has|had|say|says|mention|mentions|contain|contains|containing|mentioning|about) )?(?:the words? )?{at}(?!\w)"))
                if found:
                    self._narrowed("word", said)

    def _with(self) -> None:
        """"notes with test"."""
        found = w.WITH.search(self.text)
        if found and not w.THING.match(found[1]) and not set(found[1].split()) & w.ENDS:
            self.cut(found.start(), found.end())
            self._narrowed("word", self._as_typed(found[1].strip()))

    def _about(self) -> bool:
        found = w.ABOUT.search(self.text)
        if not found:
            return False
        subject = []
        for word in found[1].split():
            if word == "|" or word in w.ENDS and not (subject and word in ("and", "or", "than")):
                break
            subject.append(word)
        said = re.sub(r" (?:and|or|than)$", "", " ".join(subject))
        if not said:
            return False
        start = found.start(1)
        self.cut(found.start(), start + len(said))
        kept = [self._subject_of(one, bool(re.search(r"\babout\b", found[0][: start - found.start()]))) for one in re.split(r" (?:and|or|than) ", said)]
        #: "About train or garden", a word and a category: each is a side of its own, never both of one note.
        for kind in dict.fromkeys(kind for kind, _ in kept):
            for own, value in kept:
                self._narrowed(kind, value if own == kind else "")
        return True

    def _subject_of(self, said: str, about: bool) -> tuple[str, str]:
        """A category's own name after "about" is the category; any other subject is a word the notes say."""
        kind, name = self.names.get(said) or ("", self._as_typed(said))
        return ("category" if about and kind == "category" else "word", name)

    def _as_typed(self, said: str) -> str:
        """"Lisbon" with the capital it was typed with."""
        found = re.search(rf"(?<!\w){re.escape(said)}(?!\w)", self.typed, re.I)
        return found[0] if found else said

    def _name_at(self, start: int, kind: str) -> tuple[str, int]:
        """The category or tag named from `start`, longest first, a slip in it forgiven."""
        rest = self.text[start:]
        own = {said: name for said, (_, name) in self.names.items() if self.kinds(said, kind)}
        for said in sorted(own, key=len, reverse=True):
            if re.match(rf"{re.escape(said)}(?!\w)", rest):
                return self.kinds(said, kind), start + len(said)
        word = rest.split(" ")[0]
        near = question_noise.nearest(word, frozenset(said for said in own if " " not in said), english=False) if word else None
        return (self.kinds(near, kind), start + len(word)) if near else ("", start)

    def kinds(self, said: str, kind: str) -> str:
        """The name this notebook has for `said` as a tag or a category, "" for none."""
        pool = {name.lower(): name for name in (_tags(self.book) if kind == "tag" else _categories(self.book))}
        return pool.get(said, "")

    def _more_names(self, kind: str) -> None:
        """"tagged seeds or idea": the second name of a pair."""
        found = re.search(r"\| (?:and|or|than|vs|versus)(?: (?:tagged|with))? (?=\S)", self.text)
        if found:
            name, end = self._name_at(found.end(), kind)
            if name:
                self._narrowed(kind, name)
                self.cut(found.start(), end)

    def _first_words(self, start: int) -> str:
        return " ".join(word for word in self.text[start:].split("|")[0].split()[:3] if word not in w.ENDS)

    def _bare_names(self) -> None:
        """A category or a tag said on its own ("Garden notes", "in Work"). One that is also a word of such questions
        ("Links", "Work") has to be placed as a name."""
        asked = self.text
        beside = rf"|(?<=\bcompare ){{0}}(?!\w)|(?<!\w){{0}}(?= (?:and|or|vs|versus|with|to|than|against)\b)|{_AFTER_PAIR}{{0}}(?!\w)" if w.COMPARE.search(self.text) else ""
        for said, (kind, name) in sorted(self.names.items(), key=lambda row: -len(row[0])):
            if kind == "name":
                continue
            word = rf"{re.escape(said)}(?:s|es)?" if len(said) > 3 else re.escape(said)
            placed = rf"(?:(?<=\bin )|(?<=\bunder )|(?<=\bfrom )|(?<=\bthe )|(?<=\bmy )){word}(?!\w)|(?<!\w){word}(?= (?:notes?|ones?|category|folder|words)\b)" + beside.replace("{0}", word)
            #: "What about work?" names it with nothing else said.
            alone = self.follow and self.text.strip(" |") == said and not w.THING.fullmatch(said)
            own = not alone and bool(said in w.FRAME or said in w.ENDS or w.THING.fullmatch(said) or w.END.fullmatch(said) or said in _VERBS)
            for found in reversed(list(re.finditer(placed if own else rf"(?<!\w){word}(?!\w)", self.text))):
                if name not in self.narrow.get(kind, []):
                    self.narrow.setdefault(kind, []).insert(0, name)
                self.cut(found.start(), found.end())
        self._one_name(asked)
        self.take(re.compile(r"\|\s*(?:category|folder)\b"))

    def _one_name(self, asked: str) -> None:
        """"The Japan trip" with a tag for each word is one thing, the trips that mention Japan, not Japan against trip."""
        for kind, names in self.narrow.items():
            if kind in ("category", "tag") and len(names) == 2 and re.search(rf"(?<!\w){re.escape(names[0].lower())}(?:s|es)? {re.escape(names[1].lower())}(?!\w)", asked):
                self.narrow = {**self.narrow, kind: names[1:], "word": [names[0].lower()]}
                return

    # --- what is counted, and what was done with it ---

    def _things(self) -> None:
        if without := w.NOTES_WITHOUT.search(self.text):
            raise _Refused("words", without[0])
        older = self.take(w.OLD_NOTES) if re.search(r"\bwords?\b", self.text) else None
        found = list(dict.fromkeys(match.lastgroup for match in w.THING.finditer(self.text)))
        if len(found) > 1 and "notes" in found and w.HOLDING.search(self.text):
            found.remove("notes")
        self.text = w.THING.sub("|", self.text)
        if self.said.get("by") in NAMES:
            self.take(re.compile(rf"\b(?:{w.STATES[NAMES[self.said['by']]][0][0]})\b"))
        if found:
            keys = [self._state(key) for key in self._with_maps(found)]
            self.said["things"] = tuple(self._noun_of_group(["words_added" if older and key == "words" else key for key in keys]))
            return
        self._unsaid_thing()

    def _with_maps(self, found: list[str]) -> list[str]:
        """"Boards" are the mind maps too, as the Library and Chat's own list have them; "whiteboards" are not."""
        both = found == ["boards"] and "whiteboard" not in self.typed.lower() and self.said.get("op", "count") == "count"
        return [*found, "maps"] if both and self.book.all("maps") else found

    def _unsaid_thing(self) -> None:
        #: With no noun said it is the notes, or what the question before was about, in the state this one names.
        key = _base(self.before.things[0]) if self.before and self.follow else "notes"
        if key == "notes" and re.search(r"\bdue\b", self.text):
            key = "reminders"
        state = self._state(key)
        if state != key and (self.stated or key == "notes"):
            self.said["things"] = (state,)
        if self.amount and "things" not in self.said and self.said.get("op", "count") in ("count", "compare", "end", "group", "average"):
            self._amount()

    def _amount(self) -> None:
        if self.writing:
            self.said["things"] = ("words",)
        elif not (self.follow and self.before):
            raise _Refused("amount", *(one for values in self.narrow.values() for one in values if isinstance(one, str)))

    stated = False

    def _state(self, key: str) -> str:
        """The list a noun means once what was done with it is read: reminders finished, reminders still open."""
        self.stated = False
        for said, state in w.STATES.get(key, ()):
            if self.take(re.compile(rf"\b(?:{said})\b")):
                self.stated = True
                self.take(re.compile(rf"\b(?:{w.DONE if key == 'reminders' else w.MAKE})\b"))
                return state
        made = re.search(rf"\b(?:{w.MAKE})\b", self.text)
        owned = re.search(r"\b(?:do i (?:still )?have|have i got|are there)\b", self.text)
        self.text = re.sub(rf"\b(?:{w.MAKE})\b", " ", self.text)
        if key in w.STANDING and self.said.get("op", "count") == "count" and not self.periods and (owned or not made) and not (self.before and self.follow):
            return w.STANDING[key]
        return w.PLAIN.get(key, key)

    def _noun_of_group(self, keys: list[str]) -> list[str]:
        """"What categories do I have" lists them: a grouping of the notes. "Which tags did I use most" is the end of
        one. A count of them stays a count."""
        drawn = {many: by for by, many in NAMES.items()}
        if len(keys) == 1 and keys[0] in drawn:
            op = self.said.get("op")
            if op == "end" and self.said.get("by") in ("", drawn[keys[0]]) or op is None and self.said["listing"]:
                self.said.update(op=op or "group", by=drawn[keys[0]])
                return ["notes"]
        return keys

    # --- set side by side ---

    def _directions(self) -> None:
        found = self.take(w.COMPARE)
        while self.take(w.COMPARE):
            pass
        if found:
            self.said["more"] = "more" if found["more"] else "fewer" if found["fewer"] else ""
            self.said["either"] = self.said["yes_no"] and bool(re.search(r"\bor\b(?! (?:less|fewer|not)\b)", self.typed.lower())) and " than " not in self.typed.lower()
        many = max([len(self.periods), *(len(values) for values in self.narrow.values())], default=0)
        if self.said.get("op", "count") not in ("count", "compare"):
            return
        if found or many > 1:
            self.said["op"] = "compare"
        if found and many < 2:
            self._other_side()

    def _other_side(self) -> None:
        """One side said: "more than last month" is this month against it; "this week compared" is against the last."""
        if self.follow and self.before and (self.before.period or self.narrow) and (self.periods or self.narrow):
            self._beside(self.before)
            return
        one = self.periods[0] if self.periods else stats_period.named("month", self.today, self.first_day)
        if one.last == self.today:
            back = stats_period.unit_before(one)
            self.periods = [one, back] if back else [one]
        elif not self.narrow or self.periods:
            self.periods = [stats_period.named(one.grain if one.grain in ("week", "month", "year") else "month", self.today, self.first_day), one]

    def _beside(self, before: Ask) -> None:
        """"Compare that with July": the side the question before it named, put first."""
        if self.periods and before.period:
            self.periods.insert(0, before.period)
            return
        for name, values in self.narrow.items():
            values[:0] = [v for one in before.narrows if (v := getattr(one, name))]

    # --- what is left ---

    def _leftover(self, more: frozenset[str] = frozenset()) -> None:
        if self.follow and self.before:
            self.text = w.BACK_REF.sub(" ", self.text)
        self.take(w.ANY)
        fine = w.FRAME | w.ENDS | more
        left = [word for word in re.findall(r"[^\s|]+", self.text) if word not in fine and re.search(r"\w", word)]
        if left and self.times:
            self._narrowed("word", self._as_typed(" ".join(left)))
        elif left:
            raise _Refused("words", *(self._as_typed(word) for word in left))

    def _made(self) -> Ask | None:
        said, before = self.said, self.before if self.follow or self._bare() else None
        everything = said.pop("all", False)
        spoke = {name for name in ("things", "op", "by", "per") if said.get(name)}
        if not before and not spoke and not self.periods and not self.narrow:
            return self._nothing(bool(said["plain"] or everything))
        ask = Ask(**{name: value for name, value in said.items() if name in _FIELDS}, periods=tuple(self.periods), narrows=self._narrows(before))
        if before:
            ask = self._after(before, ask, spoke, everything)
        return self._settled(ask)

    def _nothing(self, counting: bool) -> None:
        """Nothing to count was named: a follow-on with no question before it, "how many" of nothing, or no count at all."""
        if self.follow or counting:
            raise _Refused("alone" if self.follow else "words")

    def _bare(self) -> bool:
        """Only the piece that changes was said ("by category", "last month"): it goes on from the question before."""
        return not self.said["plain"] and "things" not in self.said and self.said.get("op", "group") in ("group", "count") and not self.said["yes_no"]

    def _narrows(self, before: Ask | None) -> tuple[Narrow, ...]:
        size = max([1, *(len(values) for values in self.narrow.values())])
        return tuple(Narrow(**{name: values[min(i, len(values) - 1)] for name, values in self.narrow.items()}) for i in range(size))

    def _after(self, before: Ask, ask: Ask, spoke: set[str], everything: bool) -> Ask:
        """A follow-on: the question before, with what this one says put in its place."""
        periods = ask.periods or (() if everything else before.periods[:1] if "op" in spoke else before.periods)
        op, by, per = ask.op, ask.by, ask.per
        if not spoke & {"op", "by", "per"}:
            op, by, per = before.op, before.by, before.per
            if op == "why" or op == "compare" and (len(ask.periods) == 1 or len(ask.narrows) == 1 and self.narrow):
                op = "count"
        merged = self._merged(before, ask) if self.narrow else before.narrows
        things = ask.things if "things" in spoke else before.things
        return replace(ask, things=things, op=op, by=by, per=per, periods=periods, narrows=merged, least=ask.least or before.least and op == before.op)

    def _merged(self, before: Ask, ask: Ask) -> tuple[Narrow, ...]:
        """What the question before was kept to, with this one's in its place; another category or tag puts the last one out."""
        of_note = {f.name for f in fields(Narrow)} - {"weekdays", "hours"}
        drop = of_note if set(self.narrow) & {"category", "tag"} and not self._adding() else set(self.narrow)
        kept = replace(before.narrows[0], **{name: getattr(Narrow(), name) for name in drop})
        return tuple(replace(kept, **{name: getattr(one, name) for name in self.narrow}) for one in ask.narrows)

    def _adding(self) -> bool:
        return bool(re.search(r"\bones?\b|\bof (?:those|them|these)\b|\bonly\b|\bjust\b", self.typed.lower()))

    def _can_keep(self, ask: Ask) -> None:
        for key in ask.things:
            if any(one.of_note for one in ask.narrows) and not (THINGS[key].noted or key in _ON_A_NOTE):
                raise _Refused("kept", THINGS[key].many)

    def _still(self, key: str, ask: Ask) -> str:
        """What falls due today or later is what is still to do: a reminder already done is not due."""
        return "reminders_waiting" if key == "reminders_due" and ask.period and ask.period.last >= self.today else key

    def _settled(self, ask: Ask) -> Ask:
        """The question made whole, or refused where nothing is counted that way."""
        ask = replace(ask, things=("linked",) if self.linked else tuple(self._still(key, ask) for key in ask.things))
        self._can_keep(ask)
        if ask.op == "size" and ask.things[0] not in ("pictures", "files", "recordings"):
            return replace(ask, things=("storage",))
        if ask.op == "end" and not ask.by:
            if not ask.periods and ask.things == ("notes",):
                raise _Refused("words")
            return replace(ask, by="month" if not ask.period or ask.period.grain in ("year", "all", "") else "day")
        if ask.by in (*NAMES, *CLOCKS) and ask.op not in ("group", "end"):
            ask = replace(ask, op="group")
        return ask


#: A reminder or a file can hang on a note, and then a category or a tag can keep to it.
_ON_A_NOTE = frozenset(key for key in THINGS if key.startswith("reminders")) | {"pictures", "files", "storage"}
_AFTER_PAIR = "(?:" + "|".join(rf"(?<=\b{word} )" for word in ("and", "or", "vs", "versus", "with", "to", "than", "against")) + ")"
_FIELDS = frozenset(f.name for f in fields(Ask))
_VERBS = frozenset(re.findall(r"[a-z]{2,}", w.MAKE)) | frozenset("work read reading writing change plan plans review".split())
_KNOWN = frozenset(re.findall(r"[a-z]{4,}", " ".join(said for _, said in w.THINGS))) | w.FRAME | frozenset(
    "streak unlinked untagged unfiled uncategorised uncategorized vs overdue summarise summarize recap weekend weekends weekday weekdays".split()
)


def _from_side(day: date, side: str, today: date) -> tuple[date, date]:
    if side in ("since", "from"):
        return day, max(day, today)
    if side == "after":
        return day + timedelta(days=1), max(day + timedelta(days=1), today)
    return (date.min, day - timedelta(days=side == "before")) if side else (day, day)


def _base(key: str) -> str:
    head = key.split("_")[0]
    return {"edited": "notes", "words": "words", "unlinked": "notes", "untagged": "notes", "tagged": "notes", "linked": "notes"}.get(head, head)


def _unit(found: re.Match[str]) -> str:
    return next(key for key in w.UNITS if found.groupdict().get(key))


def _tags(book: Book) -> dict[str, None]:
    return dict.fromkeys(tag for facts in book.facts.values() for tag in facts.tags)


def _categories(book: Book) -> dict[str, None]:
    return dict.fromkeys(facts.category for facts in book.facts.values())


def _names(book: Book) -> dict[str, tuple[str, str]]:
    """Every name a question can keep to, in lower case: a category before a tag of the same name, a person last."""
    out = {name.lower(): ("name", name) for name in book.names}
    out.update((tag.lower(), ("tag", tag)) for tag in _tags(book))
    out.update((name.lower(), ("category", name)) for name in _categories(book) if name != UNCATEGORISED)
    return out
