"""What the note editor offers while you write (CHAT_PLAN section 2, the
note editor row; WORLD_CLASS 23): a day in the text becomes a reminder
offer, a sum written with its answer is checked, a name another note opens
with becomes a `[[link]]` offer, and the filing suggestion comes with its
reason. At most `LIMIT` offers, each pointing at the words it came from.

Nothing here reads language itself: days, people and places are the
recogniser's spans (decision 46), sums are `arithmetic.evaluate`, the
category is `lexical_filing`'s. Quoted words (straight or curly double
quotes, backticks, a fenced block, a `>` line) are someone else's and are
never offered on: "he said \"see you monday\"" sets nothing.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Iterator
from datetime import date, datetime
from itertools import chain, islice

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import arithmetic, done_jobs, lexical_filing, realise, recognise, reminder_suggest
from tessellate.ai.recognise_repeats import rule_words
from tessellate.core import clock, ring_times
from tessellate.entry import people_names
from tessellate.core.sentence_end import LINE_MARK
from tessellate.repo import reminders as reminder_repo

#: The row under the editor holds this many; more is a list nobody reads.
LIMIT = 5
#: Per kind, so one kind cannot fill the row.
PER_KIND = {"reminder": 2, "sum": 2, "link": 2, "filing": lexical_filing.CHOICES}
#: Too little text to file: the same floor the tag suggestions use.
FILING_MIN_CHARS = 20

#: An unclosed fence runs to the end of the text (`\Z`): with `re.M`, `$`
#: ended it at its own first line, so the lines of a code block were offered.
_QUOTED = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`|\"[^\"\n]*\"|“[^“”\n]*”|^[ \t]*>.*$", re.S | re.M)
_NUM = r"\d+(?:\.\d+)?"
#: A run of numbers and operators, then what follows it. In two steps, so a run with no "=" is read once: as one
#: pattern it was read again from each of its numbers (60 KB of "1+1+1" took 30 s, audit 1222 a3).
_SUM = re.compile(rf"(?<![\w.])({_NUM}(?:\s*[-+*/×x]\s*{_NUM})+)")
_EQUALS = re.compile(rf"\s*(?P<eq>=)\s*(?P<ans>-?{_NUM})?(?![\w.])")
#: A "Total:" line under a column of amounts (OPEN 1100): each line above it,
#: back to a blank line, ends in an amount, with an optional currency sign.
#: The amount may be left off ("Total:" and nothing after): the offer then writes it.
_TOTAL = re.compile(rf"^[ \t]*[*_]*(?:total|sum|subtotal)[ \t]*[:=][*_]*[ \t]*+([£$€]?)[ \t]*+(-?{_NUM})?[ \t]*$", re.I | re.M)
#: A sum written alone on its line with no "=": "12 + 30", "- 4.5 * 3 ?". The operators
#: stand apart from the numbers, so a range ("3-4 days") or a date is never read as one.
_BARE_SUM = re.compile(rf"^[ \t]*(?:[-*+][ \t]+)?({_NUM}(?:[ \t]+[-+*/×x][ \t]+{_NUM})+)[ \t]*+\??[ \t]*$", re.M)
_AMOUNT_LINE = re.compile(rf"(?<![\w.])[£$€]?[ \t]*(-?{_NUM})[ \t]*$")
#: Fewer than this is not a column.
TOTAL_MIN_AMOUNTS = 2
#: The opening bracket and quote are excluded from a span's body, so a run of `[[` or
#: `“` with no close is read once, not once per start (CodeQL, polynomial).
_LINKED = re.compile(r"\[\[[^\[\]\n]*\]\]")
_SENTENCE_END = re.compile(r"[.!?\n]")
#: `_reminder_words` folds whitespace to one space before this runs.
_DANGLING = re.compile(r" (?:on|at|by|for|from|the) ?$", re.I)


def quoted_ranges(text: str) -> list[tuple[int, int]]:
    """Where `text` quotes someone, as (start, end) pairs."""
    return [(m.start(), m.end()) for m in _QUOTED.finditer(text)]


def _inside(start: int, end: int, ranges: list[tuple[int, int]]) -> bool:
    """One of `ranges` (in text order, none overlapping) holds the span."""
    at = bisect_right(ranges, start, key=lambda span: span[0]) - 1
    return at >= 0 and end <= ranges[at][1]


def _sentence(text: str, start: int, end: int) -> tuple[int, int]:
    head = max(text.rfind(mark, 0, start) for mark in ".!?\n") + 1
    tail = _SENTENCE_END.search(text, end)
    return head, tail.start() if tail else len(text)


def _reminder_words(text: str, span: recognise.Span) -> str:
    head, tail = _sentence(text, span.start, span.end)
    #: "friday's homework": the day is part of the words, so none of it is taken out.
    owned = text[span.end:span.end + 2] in ("'s", "\u2019s")
    words = (text[head:tail] if owned else text[head:span.start] + " " + text[span.end:tail]).strip()
    words = re.sub(r" ([,;:])", r"\1", re.sub(r"\s+", " ", words))
    words = _DANGLING.sub("", words).strip(" ,;:-")
    return words[:120]


def _due(span: recognise.Span, now: datetime) -> tuple[datetime, bool] | None:
    """The moment a reminder for this span is due and whether a time was
    said; None for a day already gone."""
    value = span.value
    if isinstance(value, datetime):
        due, said = value, True
    elif isinstance(value, date):
        due, said = datetime.combine(value, ring_times.default_time(), tzinfo=now.tzinfo), False
    else:
        return None
    if due.tzinfo is None and now.tzinfo is not None:
        due = due.replace(tzinfo=now.tzinfo)
    return (due, said) if due > now else None


def _reminder_offer(text: str, span: recognise.Span, label: str, reason: str, value: dict) -> dict:
    # B72: the reminder is the timeline's row and the calendar's chip; say so.
    head, tail = _sentence(text, span.start, span.end)
    #: `line`: the whole line, which a reminder made before the note is saved is tied to it by (`noteRings`).
    return {"kind": "reminder", "start": span.start, "end": span.end, "said": span.text, "line": text[head:tail].strip(), "label": label,
            "reason": f"{reason}; a reminder goes on the timeline and the calendar", "value": value}


#: Lines that say "every" and tell of a habit yield nothing, so only so many are read: a log of them costs a moment.
_MOST_REPEATS = 8


def _line(text: str, span: recognise.Span) -> str:
    """The sentence holding `span`, its list mark off and its closing "?" kept."""
    head, tail = _sentence(text, span.start, span.end)
    return LINE_MARK.sub("", text[head:tail + (text[tail:tail + 1] == "?")].strip(), count=1)


def _noted(line: str, span: recognise.Span, now: datetime) -> dict | None:
    """The chat chip's reading of a note's line (of the part holding `span`), so both offer one time."""
    return reminder_suggest.suggest(next((c for c in reminder_suggest.clauses(line) if span.text in c), line), now, noted=True)


def _repeat_offer(text: str, span: recognise.Span, now: datetime) -> dict | None:
    """The repeating reminder the line holding `span` states, as the chat's chip reads it; a ticked line is done with."""
    head, tail = _sentence(text, span.start, span.end)
    box = LINE_MARK.match(text[text.rfind("\n", 0, span.start) + 1:tail]).group("box")
    if (box or " ") != " ":
        return None
    line = _line(text, span)
    said = _noted(line, span, now)
    if said is None or said.get("recurring", "none") == "none":
        return None
    due = said["due_at"] if said["due_at"].tzinfo else said["due_at"].replace(tzinfo=now.tzinfo)
    when = span.text + (f" at {due:%H:%M}" if said.get("clock_unsaid") else "")
    return _reminder_offer(
        text, span, f"Remind me {when}", f"“{span.text}” comes round again",
        {"text": said["text"][:120], "due_at": due.isoformat(timespec="minutes"), "recurring": said["recurring"]},
    )


def _held(taken: list[tuple[int, int]], at: int) -> bool:
    return any(head <= at < tail for head, tail in taken)


def _repeat_offers(text: str, spans: list[recognise.Span], now: datetime, taken: list) -> Iterator[dict]:
    """Each repeat's offer; `taken` gets the stretch of the line it speaks for."""
    for span in [s for s in spans if s.kind == "recurrence"][:_MOST_REPEATS]:
        if not _held(taken, span.start) and (offer := _repeat_offer(text, span, now)):
            head, tail = _sentence(text, span.start, span.end)
            clause = next((c for c in reminder_suggest.clauses(text[head:tail]) if span.text in c), text[head:tail])
            at = text.find(clause, head)
            taken.append((at, at + len(clause)))
            yield offer


def _reminders(text: str, spans: list[recognise.Span], now: datetime, quoted: list) -> Iterator[dict]:
    spans = [s for s in spans if not s.rank and not _inside(s.start, s.end, quoted)]
    #: A line that is a question, a refusal, something over or an ask of the app offers nothing (`reminder_suggest`).
    spans = [s for s in spans if not reminder_suggest.declined(_line(text, s))]
    #: The repeats first: a day in the same line ("from 5 January") is part of one, not an offer of its own.
    taken: list[tuple[int, int]] = []
    yield from _repeat_offers(text, spans, now, taken)
    yield from _day_offers(text, [s for s in spans if s.kind in ("date", "datetime") and not _held(taken, s.start)], now)


def _day_offers(text: str, spans: list[recognise.Span], now: datetime) -> Iterator[dict]:
    for span in spans:
        due = _due(span, now)
        if due is None:
            continue
        words = _reminder_words(text, span) or "this note"
        line, at, timed = _line(text, span), due[0], due[1]
        said = None if timed else _noted(line, span, now)
        if said and not said.get("clock_unsaid") and not said.get("guess") and said["due_at"].date() == at.date():
            at, timed, words = at.replace(hour=said["due_at"].hour, minute=said["due_at"].minute), True, said["text"][:120]
        value = reminder_suggest.yearly(line, {"text": words, "due_at": at.isoformat(timespec="minutes")})
        when = span.read_as + ("" if due[1] else f" at {at:%H:%M}" if timed else f" at {ring_times.default_clock()}")
        if rule := value.get("recurring"):
            when += f", {rule_words(rule)}"
        yield _reminder_offer(
            text, span, f"Remind me {when}", f"“{span.text}” reads as {span.read_as}" + ("" if timed else "; no time was said"), value)


def _same_turn(rule: str, at: datetime, due: datetime) -> bool:
    """Whether two turns of one rule are the same day of it: "weekly" on Friday is not "weekly" on Tuesday."""
    by = "BY" in rule  # the days are written into the rule, so the rules being equal says it
    if rule == "weekly" or ("FREQ=WEEKLY" in rule and not by):
        return at.weekday() == due.weekday()
    if rule == "monthly" or ("FREQ=MONTHLY" in rule and not by):
        return at.day == due.day
    if rule == "yearly" or ("FREQ=YEARLY" in rule and not by):
        return (at.month, at.day) == (due.month, due.day)
    return True


def _not_set(session: Session, found: Iterator[dict], entry_id: int | None) -> Iterator[dict]:
    """The reminder offers the note being edited has no open reminder for already. The repeats come first and are few
    (`_MOST_REPEATS`), so they are weighed together; the days are taken one by one, only as far as the row shows."""
    held = [
        (clock.naive_utc(reminder.due_at), reminder.text, reminder.recurring)
        for reminder in (reminder_repo.open_on_notes(session, [entry_id]) if entry_id else [])
    ]
    repeats: list[dict] = []
    once: Iterator[dict] = iter(())
    for offer in found:
        if offer["value"].get("recurring", "none") == "none":
            once = chain([offer], found)
            break
        repeats.append(offer)
    gone = _repeats_set([offer["value"] for offer in repeats], held)
    yield from (offer for i, offer in enumerate(repeats) if i not in gone)
    yield from (offer for offer in once if not _once_set(offer["value"], held))


def _once_set(value: dict, held: list[tuple]) -> bool:
    """A reminder already stands for this job at this moment."""
    due = clock.naive_utc(datetime.fromisoformat(value["due_at"]))
    return any(at == due and done_jobs.same_job(value["text"], words) for at, words, _rule in held)


def _repeats_set(values: list[dict], held: list[tuple]) -> set[int]:
    """Which repeat offers a reminder already covers: the same job on the same repeat, whenever its next turn now is
    (ticked on, moved, or read another day). Each reminder holds the offer of its own day first, so "Gym every Friday"
    is still offered once Tuesday's is set."""
    same = [_same_repeats(value, held) for value in values]
    own = [_own_day(value, mine, held) for value, mine in zip(values, same, strict=True)]
    gone = {i for i, mine in enumerate(own) if mine is not None}
    used = {mine for mine in own if mine is not None}
    for i, mine in enumerate(same):
        spare = next((n for n in mine if n not in used), None)
        if i not in gone and spare is not None:
            gone.add(i)
            used.add(spare)
    return gone


def _same_repeats(value: dict, held: list[tuple]) -> list[int]:
    """The reminders that are this offer's job, on its repeat."""
    return [n for n, (_at, words, rule) in enumerate(held) if rule == value["recurring"] and done_jobs.same_job(value["text"], words)]


def _own_day(value: dict, mine: list[int], held: list[tuple]) -> int | None:
    """The one of `mine` whose turn falls on this offer's day."""
    due = clock.naive_utc(datetime.fromisoformat(value["due_at"]))
    return next((n for n in mine if _same_turn(value["recurring"], held[n][0], due)), None)


def _sum_offer(sum_: re.Match, equals: re.Match | None, worked: float, said: str | None) -> dict:
    """The offer for one sum: the answer replaced when one was written, else added
    after the expression (after "=" when it has one, with " = " when it has none)."""
    right = arithmetic.spoken(worked).replace(",", "")
    expr = re.sub(r"\s+", " ", sum_.group(1))
    if said is not None:
        start, end, replace = equals.start("ans"), equals.end("ans"), right
    else:
        start = end = equals.end("eq") if equals else sum_.end(1)
        replace = f" {right}" if equals else f" = {right}"
    return {
        "kind": "sum", "start": start, "end": end, "said": said or "",
        "label": f"{expr} = {right}",
        "reason": f"{expr} is {right}, not {said}" if said is not None else f"{expr} is {right}",
        "value": {"replace": replace},
    }


def _written_sums(text: str) -> Iterator[tuple[re.Match, re.Match | None]]:
    """Each sum with the "=" after it, then each one alone on its line (None)."""
    at = 0
    while sum_ := _SUM.search(text, at):
        equals = _EQUALS.match(text, sum_.end())
        at = (equals or sum_).end()
        if equals:
            yield sum_, equals
    yield from ((sum_, None) for sum_ in _BARE_SUM.finditer(text))


def _sums(text: str, quoted: list) -> Iterator[dict]:
    """A sum written with its answer is checked; one written with "=" and no answer, or
    alone on its line with no "=", is offered its answer."""
    for sum_, equals in _written_sums(text):
        if _inside(sum_.start(), (equals or sum_).end(), quoted):
            continue
        try:
            worked = arithmetic.evaluate(sum_.group(1))
        except arithmetic.NotArithmetic:
            continue
        said = equals.group("ans") if equals else None
        if said is None or abs(float(said) - worked) >= 1e-9:
            yield _sum_offer(sum_, equals, worked, said)


def _column_above(text: str, at: int) -> list[str]:
    """The amounts on the lines above `at`, back to a blank or a line with none."""
    amounts = []
    end = at
    while text.endswith("\n", 0, end) and end:
        end -= 1
    while end >= 0:
        start = text.rfind("\n", 0, end) + 1
        amount = _AMOUNT_LINE.search(text[start:end])
        if amount is None:
            break
        amounts.append(amount.group(1))
        end = start - 1
    return amounts


def _total_offer(found: re.Match, amounts: list[str], worked: float, said: str | None) -> dict:
    #: Written to the places the column is written to: £6.70, not £6.7.
    places = max(len(a.partition(".")[2]) for a in [*amounts, said or ""])
    right = f"{worked:.{places}f}"
    if said is None:
        spaced = found.group(1) or found.group(0).endswith(" ")
        start = end = found.end()
        replace = right if spaced else " " + right
    else:
        start, end, replace = found.start(2), found.end(2), right
    return {
        "kind": "sum", "start": start, "end": end, "said": said or "",
        "label": f"Total = {found.group(1)}{right}",
        "reason": f"the {len(amounts)} amounts above add up to {right}" + ("" if said is None else f", not {said}"),
        "value": {"replace": replace},
    }


def _totals(text: str, quoted: list) -> Iterator[dict]:
    """A "Total:" line that does not add up the amounts listed above it, or has no
    amount yet."""
    for found in _TOTAL.finditer(text):
        amounts = [] if _inside(found.start(), found.end(), quoted) else _column_above(text, found.start())
        worked = sum(float(a) for a in amounts)
        said = found.group(2)
        if len(amounts) >= TOTAL_MIN_AMOUNTS and (said is None or abs(float(said) - worked) >= 1e-9):
            yield _total_offer(found, amounts, worked, said)


def _names(session: Session, text: str, spans: list[recognise.Span]) -> list[tuple[int, int, str, str]]:
    """(start, end, said, name) for each person or place the recogniser read and each entity the notebook knows,
    found in `text` as whole words. `name` is what the notebook calls the one `said` is an other name of."""
    low = text.lower()
    seen: dict[str, tuple[int, int, str, str]] = {}
    for span in spans:
        if span.kind in ("person", "place") and not span.rank:
            seen.setdefault(span.text.lower(), (span.start, span.end, span.text, span.text))
    from tessellate.core.database import Entity

    for name in session.scalars(select(Entity.name).limit(5000)):
        key = (name or "").strip().lower()
        if len(key) < 3 or key in seen or key not in low:
            continue
        found = re.search(r"(?<!\w)" + re.escape(key) + r"(?!\w)", low)
        if found:
            seen[key] = (*found.span(), text[slice(*found.span())], text[slice(*found.span())])
    for person in people_names.book(session).people:
        hits = [(at, end) for other in person.others for at, end in people_names.spans(text, other)]
        if hits and person.name.lower() not in seen:
            at, end = min(hits)
            seen[text[at:end].lower()] = (at, end, text[at:end], person.name)
    return sorted(seen.values())


def _links(session: Session, text: str, spans: list[recognise.Span], quoted: list, entry_id: int | None) -> Iterator[dict]:
    from tessellate.entry.manager_wiki import find_by_wiki_name

    linked = [(m.start(), m.end()) for m in _LINKED.finditer(text)]
    for start, end, said, name in _names(session, text, spans):
        if _inside(start, end, quoted) or _inside(start, end, linked):
            continue
        note = find_by_wiki_name(session, name) or (find_by_wiki_name(session, said) if name != said else None)
        if note is None or note.id == entry_id:
            continue
        opening = re.sub(r"\s+", " ", (note.content or "").lstrip("# ").strip())[:48]
        #: "[[Genevieve|Gen]]": the link goes to the note's own name and the sentence keeps its word.
        link = f"[[{said}]]" if name == said or not find_by_wiki_name(session, name) else f"[[{name}|{said}]]"
        yield {
            "kind": "link", "start": start, "end": end, "said": said,
            "label": f"Link {link}",
            "reason": f"A note opens with “{opening}”",
            "value": {"replace": link, "entry_id": note.id},
        }


def _filed_by_person(session: Session, entry_id: int | None) -> bool:
    """Whether the person chose this note's category: an edit then offers no other (audit 2026-12-22: 14 of 71 offers, none right)."""
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    entry = session.get(Entry, entry_id) if entry_id else None
    return bool(entry and entry.user_filed) and manager.category_name_for(session, entry) != manager.UNCATEGORISED


def _filing(session: Session, text: str, entry_id: int | None, category: str | None) -> list[dict]:
    """The one filing decision (`lexical_filing.filing_call`, INBOX 1583):
    "File in X" where a save would file it (`decided`), else the two or three
    choices it waits on, each with the words that put it forward. Nothing once
    the person has picked one of them."""
    if len(text.strip()) < FILING_MIN_CHARS or _filed_by_person(session, entry_id):
        return []
    call = lexical_filing.filing_call(session, text, exclude_entry_id=entry_id)
    if category and category in {name for name, _ in call.candidates}:
        return []
    if call.category:
        picks = [(call.category, call.why)]
    else:
        picks = [(name, f"{why} {call.why}") for name, why in call.choices]
    #: `waits`: the one line the row says for choices ("A close call between ...").
    return [{"kind": "filing", "start": -1, "end": -1, "said": "", "label": f"File in {name}", "reason": why,
             "waits": "" if call.category else call.why,
             "value": {"category": name, "decided": bool(call.category)}} for name, why in picks]


def offers(session: Session, text: str, *, now: datetime, entry_id: int | None = None,
           category: str | None = None, locale: str | None = None, title: str = "", skip: tuple = ()) -> list[dict]:
    """The editor's offers for `text`, in the order the row shows them. A
    `title` is filed with the text, as a save files it, and offered on never."""
    text = str(text or "")
    if not text.strip():
        return []
    quoted = quoted_ranges(text)
    spans = recognise.recognise(text, now=now, locale=locale or "en-GB")
    #: Only as many of a kind as the row can show are worked out: a log of 3,000 dates is not 3,000 reminders.
    found = [
        #: One already taken gives up its place to the next (L-general-10805): a note not yet saved holds none to weigh.
        *islice((o for o in _not_set(session, _reminders(text, spans, now, quoted), entry_id)
                 if f'{o["said"]}:{o["label"]}:{o["line"]}' not in skip), PER_KIND["reminder"]),
        *islice(_sums(text, quoted), PER_KIND["sum"]),
        *islice(_totals(text, quoted), PER_KIND["sum"]),
        *islice(_links(session, text, spans, quoted, entry_id), PER_KIND["link"]),
        *_filing(session, f"# {title.strip()}\n\n{text}" if title.strip() else text, entry_id, category),
    ]
    out: list[dict] = []
    taken: dict[str, int] = {}
    for offer in found:
        if taken.get(offer["kind"], 0) >= PER_KIND[offer["kind"]]:
            continue
        taken[offer["kind"]] = taken.get(offer["kind"], 0) + 1
        out.append(offer)
        if len(out) >= LIMIT:
            break
    return out


def date_chip(text: str, *, now: datetime, locale: str | None = None) -> dict | None:
    """The first day a short text names, for a chip on it (a board's sticky,
    CHAT_PLAN section 2): the words, the day said short ("Fri 16 Oct, 15:00"),
    how it was read, and, for a day still to come, the reminder it offers.
    Quoted words are skipped as in the editor; None when no day is named."""
    text = str(text or "")
    if not text.strip():
        return None
    quoted = quoted_ranges(text)
    #: A repeat first: in "due at month end every month" the day is part of it.
    for span in sorted(recognise.recognise(text, now=now, locale=locale or "en-GB"), key=lambda s: s.kind != "recurrence"):
        if span.rank or span.kind not in ("date", "datetime", "recurrence") or _inside(span.start, span.end, quoted):
            continue
        offer = next(_reminders(text, [span], now, quoted), None)
        if span.kind == "recurrence":
            if offer is None:
                continue
            value = datetime.fromisoformat(offer["value"]["due_at"])
        else:
            value = span.value
        day = value.date() if isinstance(value, datetime) else value
        short = realise.say_day(day, now.date(), short=True) + (f", {value:%H:%M}" if isinstance(value, datetime) else "")
        return {"said": span.text, "short": short, "read_as": span.read_as, "start": span.start, "end": span.end,
                "reminder": offer["value"] if offer else None}
    return None
