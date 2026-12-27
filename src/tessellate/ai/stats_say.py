"""The counted answer to a question `stats_read.py` read: a sentence that answers first, a chart where there are several
numbers, what each number opens, and what can be asked next (owner, 2026-12-22). No model, and nothing here is worked
out twice: a figure is `stats_book.items` measured, and its `opens` names the same items."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import realise, stats_book, stats_group, stats_period, stats_read, stats_words
from tessellate.ai.activity_new import runs
from tessellate.ai.recognise_units import COUNT_NUMBER_WORDS
from tessellate.ai.stat_answer import StatAnswer
from tessellate.ai.stats_book import THINGS, Book, Item, Narrow
from tessellate.ai.stats_group import Bar
from tessellate.ai.stats_period import Period
from tessellate.ai.stats_phrase import UNIT_SAID, Desk, amount, filled, hours_said, kept_to, opens, question, sentence, size
from tessellate.ai.stats_phrase import rows as phrase_rows
from tessellate.ai.stats_read import Ask, Miss
from tessellate.core import clock
from tessellate.core.listing import listed


@dataclass
class Counted(StatAnswer):
    """A `StatAnswer` with what the Statistics page draws beside it. `asked` is the question in full words, which the
    next question is read after; `opens` the items the answer's own number is of."""

    value: int | None = None
    opens: dict | None = None
    chart: dict | None = None
    next: list[str] = field(default_factory=list)
    asked: str = ""
    things: list[dict] = field(default_factory=list)
    """What a list names, a row each that opens it: {"title", "side", "kind", "id"}."""


# --- the answers ---------------------------------------------------------------------


def answer(ask: Ask, book: Book, session: Session, now: datetime, first_day: int = 0) -> Counted | None:
    """The answer to one read question; None for the two the usage ledger answers (`stats_ask.py`)."""
    desk = Desk(book, session, now, first_day)
    say = _SAY.get(ask.op)
    if say is None:
        return None
    said = say(ask, desk)
    return replace(said, asked=question(ask, now.date(), first_day), next=[question(one, now.date(), first_day) for one in _next(ask, desk, said)])


def _one(kind: str, text: str, key: str, period: Period | None, narrow: Narrow, n: int, label: str = "") -> Counted:
    at = opens(key, period, narrow)
    return Counted(kind, text, [{"label": label or THINGS[key].many or "size", "count": n, "opens": at}], value=n, opens=at if n else None)


def _none(ask: Ask, desk: Desk, key: str = "") -> Counted:
    """The sentence of a nought, for a question that had nothing to work on: "You wrote no notes in May 2024."."""
    drawn = stats_read.NAMES.get(ask.by) if ask.things == ("notes",) and desk.count("notes", ask.period, ask.narrows[0]) else None
    of = (key or drawn or ask.things[0], ask.period, ask.narrows[0])
    return _one(ask.op, sentence(desk, *of, 0) + ".", *of, 0)


def _count(ask: Ask, desk: Desk) -> Counted:
    narrow, period = ask.narrows[0], ask.period
    parts, facts = [], []
    for key in ask.things:
        n = desk.count(key, period, narrow)
        said = sentence(desk, key, period, narrow, n)
        if key == "words" and n and len(ask.things) == 1:
            said += f", in {amount(THINGS['notes'], desk.count('notes', period, narrow))}"
        parts.append(said)
        facts.append({"label": THINGS[key].many or "size", "count": n, "opens": opens(key, period, narrow)})
    text = _one_sentence(parts) + "." + _beside(ask, desk)
    if ask.yes_no and len(parts) == 1:
        n = facts[0]["count"]
        text = f"Yes: {text[0].lower() + text[1:] if text.startswith('You') else text}" if n else f"No. {text}"
    return Counted("mention-count" if narrow.word else "count", text, facts, value=facts[0]["count"], opens=facts[0]["opens"] if facts[0]["count"] else None)


def _one_sentence(parts: list[str]) -> str:
    """Counts told alike as one sentence: "You have 2 boards" and "You have 1 mind map" are "You have 2 boards and 1
    mind map". Counts told differently stay sentences of their own."""
    told = [re.match(r"(\D+ )(\d.*)", part) for part in parts]
    if len(parts) < 2 or not all(told) or len({found[1] for found in told if found}) > 1:
        return ". ".join(parts)
    counts = [found[2].split() for found in told if found]
    alike = 0
    while all(len(words) > alike + 2 for words in counts) and len({words[-1 - alike] for words in counts}) == 1:
        alike += 1
    held = [" ".join(words[: len(words) - alike]) for words in counts]
    return " ".join([told[0][1].strip(), listed(held), *counts[0][len(counts[0]) - alike :]])


def _beside(ask: Ask, desk: Desk) -> str:
    """The one thing worth knowing beside a count: how many of the open reminders are overdue, and where no note says a
    word that is also a tag, the notes with that tag."""
    if ask.things == ("reminders_open",) and not ask.period:
        late = desk.count("reminders_overdue", None, ask.narrows[0])
        return f" {late:,} of them {'is' if late == 1 else 'are'} overdue." if late else ""
    return ""


def _bars(ask: Ask, desk: Desk) -> list[Bar]:
    period = ask.period or stats_period.named("all", desk.today)
    return stats_group.grouped(desk.book, desk.session, ask.things[0], period, ask.narrows[0], ask.by, desk.first_day)


_ROWS = 12


def _chart(ask: Ask, bars: list[Bar], title: str) -> dict | None:
    """The chart under an answer: drawn only where there is a shape to see (two bars or more)."""
    if sum(1 for bar in bars if bar.value) < 2:
        return None
    timed = ask.by in stats_group.TIMES
    rows = bars if timed or ask.by in stats_group.CLOCKS else bars[:_ROWS]
    thing = THINGS[ask.things[0]]
    return {
        "kind": "line" if timed and len(rows) > 14 else "bar", "by": ask.by, "title": title, "unit": [thing.one, thing.many],
        "rows": phrase_rows(thing.key, rows, ask.by),
    }


def _facts(key: str, bars: list[Bar]) -> list[dict]:
    return [{"label": bar.label, "count": bar.value, "opens": opens(key, bar.period, bar.narrow)} for bar in bars]


def _heading(ask: Ask, desk: Desk) -> str:
    thing = THINGS[ask.things[0]]
    unit = UNIT_SAID.get(ask.by, ask.by)
    return f"{(thing.many or 'space').capitalize()}{kept_to(ask.narrows[0], thing)} by {unit}{desk.when(ask.period)}"


def _group(ask: Ask, desk: Desk) -> Counted:
    key, bars = ask.things[0], _bars(ask, desk)
    shown = [bar for bar in bars if bar.value]
    title = _heading(ask, desk)
    if not shown:
        return _none(ask, desk)
    listed = shown if len(shown) <= 6 or ask.by in stats_group.CLOCKS else shown[-6:] if ask.by in stats_group.TIMES else shown[:6]
    over = len(shown) - len(listed)
    lead = f"{title}: " if len(listed) == len(shown) or ask.by not in stats_group.TIMES else f"{title}, the latest six: "
    text = lead + ", ".join(f"{_bar_said(ask.by, bar)} {_n(key, bar.value)}" for bar in listed)
    text += f", and {over} more." if over and ask.by not in stats_group.TIMES else "."
    return Counted("group", text, _facts(key, shown), chart=_chart(ask, bars, title))


def _n(key: str, n: int) -> str:
    return size(n) if THINGS[key].measure == "bytes" else f"{n:,}"


def _bar_said(by: str, bar: Bar) -> str:
    first = bar.period.first
    if by in ("day", "week"):
        return f"{'the week of ' if by == 'week' else ''}{stats_period.day_words(first)}"
    return f"{first:%B %Y}" if by == "month" else bar.label


def _end(ask: Ask, desk: Desk) -> Counted:
    """The most or least of a grouping. A tie is said as one, never broken by the alphabet."""
    key, bars = ask.things[0], _bars(ask, desk)
    title = _heading(ask, desk)
    if ask.least and ask.by in stats_group.TIMES:
        bars = [bar for bar in bars if bar.period.whole] or bars
    if not any(bar.value for bar in bars):
        return _none(ask, desk)
    best = (min if ask.least else max)(bar.value for bar in bars)
    tied = [bar for bar in bars if bar.value == best]
    text = _winner(ask, desk, [_at_said(ask.by, bar) for bar in tied], best)
    lead = sorted(bars, key=lambda bar: bar.value != best)[:8]
    done = Counted("end", text, _facts(key, lead), value=best, chart=_chart(ask, bars, title))
    return replace(done, opens=opens(key, tied[0].period, tied[0].narrow)) if best and len(tied) == 1 else done


#: More names than this level at the top are not a finding, and are counted out instead of listed.
_TIES = 4


def _winner(ask: Ask, desk: Desk, names: list[str], best: int) -> str:
    thing, when, n = THINGS[ask.things[0]], desk.when(ask.period), _n(ask.things[0], best)
    if len(names) > _TIES:
        unit, extreme = UNIT_SAID.get(ask.by, ask.by), "fewest" if ask.least else "most"
        return f"No {unit} stands out{when}: {len(names)} of them have {n} {thing.noun(best)} each, the {extreme}."
    who = listed(names)
    extreme, inside = f"the {'fewest' if ask.least else 'most'} {thing.many}", kept_to(ask.narrows[0], thing)
    #: The page beside it is on one period, so a winner of the whole notebook says so.
    each = (" each" if len(names) > 1 else "") + ("" if when else ", over all time")
    if ask.by not in stats_group.NAMES:
        return f"{filled(thing.said, extreme, inside, f'{when} {who}')}: {n}{each}."
    #: A person comes up; a category has. "Gen is in the most notes: 4, over all time" read as a table's caption.
    if ask.by == "person" and ask.things[0] == "notes" and not ask.least and not inside:
        return f"{who} {'come' if len(names) > 1 else 'comes'} up most{when}, in {realise.count_word(best)} {thing.noun(best)}{each}."
    has = {"person": ("is in", "are in")}.get(ask.by, ("has", "have"))[len(names) > 1]
    return f"{who} {has} {extreme}{inside}{when}: {n}{each}."


def _at_said(by: str, bar: Bar) -> str:
    if by == "hour":
        return hours_said(bar.narrow.hours)
    said = _bar_said(by, bar) + ("s" if by == "weekday" else "")
    return said if by in stats_group.NAMES else f"{'on' if by in ('day', 'weekday') else 'in'} {said}"


def _side(ask: Ask, desk: Desk) -> list[tuple[Period | None, Narrow]]:
    n = max(len(ask.periods), len(ask.narrows))
    return [(ask.periods[min(i, len(ask.periods) - 1)] if ask.periods else None, ask.narrows[min(i, len(ask.narrows) - 1)]) for i in range(n)]


def _alike(sides: list[tuple[Period | None, Narrow]]) -> tuple[list[tuple[Period | None, Narrow]], Period | None]:
    """Like set against like: a week three days old goes against the same three days of the week before, and the whole
    of that week is said beside it. The second value is that whole, None where the two were alike already."""
    if len(sides) != 2 or not sides[0][0] or not sides[1][0]:
        return sides, None
    for now, then in ((0, 1), (1, 0)):
        part, whole = sides[now][0], sides[then][0]
        same = part.before()
        if not part.whole and same and same.first == whole.first and whole.whole:
            sides = list(sides)
            sides[then] = (same, sides[then][1])
            return sides, whole
    return sides, None


def _compare(ask: Ask, desk: Desk) -> Counted:
    key, thing = ask.things[0], THINGS[ask.things[0]]
    sides, whole = _alike(_side(ask, desk))
    counts = [desk.count(key, period, narrow) for period, narrow in sides]
    labels = [_side_label(sides, i, desk, whole) for i in range(len(sides))]
    first = sentence(desk, key, *sides[0], counts[0])
    if first.endswith(f"{sides[0][1].word}") and " mention" in first and first[0].isdigit():
        labels = [label.removeprefix("that ") for label in labels]
    rest = [f"{_n(key, n) if n else 'none'} {label}" for n, label in zip(counts[1:], labels[1:], strict=True)]
    if len(sides) > 2:
        text = f"{first} and {' and '.join(rest)}, {_n(key, sum(counts))} in all."
    else:
        both = f"{first} and {rest[0]}"
        if whole:
            both = f"{first} so far, against {rest[0]} ({_n(key, desk.count(key, whole, sides[1][1]))} in all of {_whole_said(whole, desk)})"
        named = _named_side(ask, sides, counts, labels)
        text = f"{named}{both}." if named else f"{_verdict(ask, counts)}{both}. That is {_gap(key, counts[0] - counts[1])}."
    facts = _side_facts(key, sides, counts, labels)
    rows = [{"label": f["label"], "value": f["count"], "opens": f["opens"]} for f in facts]
    chart = {"kind": "bar", "by": "", "title": f"{thing.many.capitalize()} compared", "unit": [thing.one, thing.many], "rows": rows}
    return Counted("compare", text, facts, chart=chart if len(sides) - counts.count(0) > 1 else None)


def _side_facts(key: str, sides: list, counts: list[int], labels: list[str]) -> list[dict]:
    return [
        {"label": label[0].upper() + label[1:], "count": n, "opens": opens(key, period, narrow)}
        for (period, narrow), n, label in zip(sides, counts, labels, strict=True)
    ]


def _gap(key: str, gap: int) -> str:
    return f"{_n(key, abs(gap))} {'more' if gap > 0 else 'fewer'}" if gap else "the same"


def _whole_said(whole: Period, desk: Desk) -> str:
    return stats_period.words(whole, desk.today, desk.first_day).removeprefix("in ")


def _side_label(sides: list, i: int, desk: Desk, whole: Period | None) -> str:
    period, narrow = sides[i]
    if len({p for p, _ in sides}) > 1:
        if whole and period and period.before() is None or whole and period and period.first == whole.first:
            part = sides[1 - i][0]
            return {"week": "in the same days last week"}.get(part.grain) or f"in {stats_period.against_words(part, desk.today, desk.first_day)}"
        return desk.when(period).strip() or "in all"
    return kept_to(narrow, THINGS["notes"]).strip() or "in all"


def _verdict(ask: Ask, counts: list[int]) -> str:
    """The yes or the no a question of more or fewer is owed, before the numbers."""
    if not (ask.yes_no and ask.periods and ask.more) or ask.either:
        return ""
    right = counts[0] > counts[1] if ask.more == "more" else counts[0] < counts[1]
    return "Yes. " if right else "The same. " if counts[0] == counts[1] else "No. "


def _named_side(ask: Ask, sides: list, counts: list[int], labels: list[str]) -> str:
    """"In July 2026, 21 more. ": the one of the two that "June or July" asks for, and by how much."""
    of_days = len({period for period, _ in sides}) > 1
    if counts[0] == counts[1] or not (ask.either or (ask.yes_no or ask.more) and not of_days):
        return ""
    fewer = ask.more == "fewer"
    name = labels[0 if (counts[0] > counts[1]) != fewer else 1]
    if not of_days:
        name = name.removeprefix("in ") if sides[0][1].category or sides[1][1].category else name.removeprefix("that mention ")
    gap = abs(counts[0] - counts[1])
    return f"{name[0].upper() + name[1:]}, {_gap(ask.things[0], -gap if fewer else gap)}. "


def _average(ask: Ask, desk: Desk) -> Counted:
    narrow, period = ask.narrows[0], ask.period
    if ask.per == "note" and ask.by:
        return _length_by(ask, desk)
    if ask.per == "note":
        n, words = desk.count("notes", period, narrow), desk.count("words", period, narrow)
        each = round(words / n) if n else 0
        inside = kept_to(narrow, THINGS["notes"])
        whose = f"The notes you wrote{inside}{desk.when(period)}" if desk.when(period) else f"Your notes{inside}"
        text = f"{whose} average {each:,} {'word' if each == 1 else 'words'} each, across {amount(THINGS['notes'], n)}." if n else sentence(desk, "notes", period, narrow, 0) + "."
        at = opens("notes", period, narrow)
        return Counted("average", text, [{"label": "words per note", "count": each}, {"label": "notes", "count": n, "opens": at}], value=each, opens=at if n else None)
    key = ask.things[0]
    bars = stats_group.grouped(desk.book, desk.session, key, period or stats_period.named("all", desk.today), narrow, ask.per, desk.first_day)
    n = desk.count(key, period, narrow)
    if not n:
        return _none(ask, desk)
    if len(bars) == 1:
        #: "and in June?" after a figure a month: one month has a count, not an average.
        return _count(replace(ask, op="count", per=""), desk)
    each = n / len(bars)
    said = f"{each:,.1f}".removesuffix(".0")
    spread = f"{len(bars)} {ask.per}{'' if len(bars) == 1 else 's'}"
    text = filled(THINGS[key].said, f"{said} {THINGS[key].one if said == '1' else THINGS[key].many}", kept_to(narrow, THINGS[key]), f" a {ask.per} on average{desk.when(period)}") + f": {n:,} over {spread}."
    return Counted("average", text, [{"label": f"per {ask.per}", "count": round(each)}, {"label": THINGS[key].many, "count": n, "opens": opens(key, period, narrow)}],
                   opens=opens(key, period, narrow), chart=_chart(replace(ask, by=ask.per), bars, f"{THINGS[key].many.capitalize()} by {ask.per}"))


def _length_by(ask: Ask, desk: Desk) -> Counted:
    """"Words per note by month": an average for each, which opens nothing, as it is no count of things."""
    noted = replace(ask, things=("notes",))
    each = [replace(bar, value=round(desk.count("words", bar.period, bar.narrow) / bar.value)) for bar in _bars(noted, desk) if bar.value]
    if not each:
        return _none(noted, desk)
    title = f"Words per note by {ask.by}{kept_to(ask.narrows[0], THINGS['notes'])}{desk.when(ask.period)}"
    chart = _chart(replace(ask, things=("words",)), each, title)
    if chart:
        chart["rows"] = [{**row, "opens": None} for row in chart["rows"]]
    said = ", ".join(f"{_bar_said(ask.by, bar)} {bar.value:,}" for bar in each[-6:])
    lead = title if len(each) < 7 else f"{title}, the {'latest' if ask.by in stats_group.TIMES else 'last'} six"
    return Counted("average", f"{lead}: {said}.", [{"label": bar.label, "count": bar.value} for bar in each], chart=chart)


#: A share of a thing that is itself part of another.
_WHOLE = {
    **dict.fromkeys(stats_book.HOLDING, "notes"),
    "unlinked": "notes", "linked": "notes", "untagged": "notes", "tagged": "notes", "edited": "notes", "reminders_late": "reminders_done", "reminders_on_time": "reminders_done",
    "reminders_done": "reminders", "reminders_overdue": "reminders_open", "reminders_open": "reminders", "goals_done": "goals", "goals_open": "goals",
    "promises_kept": "promises", "promises_open": "promises",
}


def _share(ask: Ask, desk: Desk) -> Counted:
    key, narrow, period = ask.things[0], ask.narrows[0], ask.period
    whole_key = key if narrow.of_note or narrow.of_time else _WHOLE.get(key, key)
    if whole_key == key and not (narrow.of_note or narrow.of_time):
        return replace(_count(replace(ask, op="count"), desk), kind="share")
    whole = Narrow() if whole_key == key else narrow
    part, total = desk.count(key, period, narrow), desk.count(whole_key, period, whole)
    if not total:
        return _one("share", sentence(desk, whole_key, period, whole, 0) + ".", whole_key, period, whole, 0)
    thing, when = THINGS[whole_key], desk.when(period)
    kept = kept_to(narrow, thing, part) if whole_key == key else ""
    noun = "finished reminders" if whole_key == "reminders_done" else thing.many
    what = _kept_said(kept, narrow) if kept else _part_said(key, whole_key)
    text = f"{part:,} of your {total:,} {noun}{when}{what}, {round(100 * part / total)}%."
    rows = [{"label": (kept.strip() or _state_said(key)).capitalize(), "count": part, "opens": opens(key, period, narrow)}, {"label": f"All {thing.many}", "count": total, "opens": opens(whole_key, period, whole)}]
    return Counted("share", text, rows, value=part, opens=rows[0]["opens"] if part else None)


def _kept_said(kept: str, narrow: Narrow) -> str:
    """"are in Work", "were on weekends", "mention Priya": the verb a share's part takes."""
    if kept.startswith(" that"):
        return kept.replace(" that", "")
    return f" {'are' if narrow.of_note else 'were'}{kept}"


def _part_said(key: str, whole_key: str) -> str:
    if whole_key == "reminders_done":
        return f" were {_state_said(key).removeprefix('done ')}"
    own = {**{held: f"have {one}" for held, one in stats_book.HOLDING.items()}, "unlinked": "have no link", "untagged": "have no tag", "tagged": "have a tag", "linked": "have a link", "edited": "were edited"}
    return f" {own.get(key) or f'are {_state_said(key)}'}"


def _state_said(key: str) -> str:
    return {"done": "done", "late": "done late", "time": "done on time", "open": "still open", "overdue": "overdue", "kept": "kept"}.get(key.split("_")[-1], key)


def _streak(ask: Ask, desk: Desk) -> Counted:
    narrow, period = ask.narrows[0], ask.period
    days = sorted({item.at.date() for item in desk.items("notes", period, narrow)})
    when, inside = desk.when(period), kept_to(narrow, THINGS["notes"])
    if not days:
        return _none(ask, desk, "notes")
    spans = [(first, last, (last - first).days + 1) for first, last in runs(set(days))]
    on_now = next((run for run in spans if (desk.today - run[1]).days <= 1), None)
    if ask.per == "current":
        if on_now is None:
            return _one("streak", f"You are on no streak now: your last note{inside} was {_ago(days[-1], desk.today)}.", "notes", period, narrow, 0)
        first, last, n = on_now
        text = f"Your current writing streak is {_run_said(n)}, {_run_days(first, last, desk)}."
    else:
        first, last, n = max(spans, key=lambda run: (run[2], run[1]))
        text = f"Your longest writing streak{inside}{when} is {_run_said(n)}, {_run_days(first, last, desk)}."
        if on_now and on_now[2] == n and not period:
            text += " You are on one as long now." if on_now[0] != first else " You are on it now."
    at = opens("days", Period(first, last), narrow)
    return Counted("streak", text, [{"label": "days", "count": n, "opens": at}], value=n, opens=at)


def _run_said(n: int) -> str:
    small = "one two three four five six seven eight nine ten".split()
    said = small[n - 1] if n <= 10 else f"{n:,}"
    return "one day" if n == 1 else f"{said} days in a row, a note each day"


def _run_days(first: date, last: date, desk: Desk) -> str:
    span = Period(first, last)
    said = stats_period.span_words(span, desk.today)
    return re.sub(r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) ", "", said)


def _ago(day: date, today: date) -> str:
    n = (today - day).days
    return {0: "today", 1: "yesterday"}.get(n) or f"{n:,} days ago"


def _last(ask: Ask, desk: Desk) -> Counted:
    """The last or first time something was done, by its own day."""
    key, narrow = ask.things[0], ask.narrows[0]
    found = [item for item in stats_group.dated(desk.book, desk.session, key, ask.period or stats_period.named("all", desk.today), narrow, desk.items(key, ask.period, narrow)) if item.at <= desk.now]
    if not found:
        return _none(ask, desk)
    item = (min if ask.op == "first" else max)(found, key=lambda one: one.at)
    day, ago = item.at.date(), (desk.today - item.at.date()).days
    did = THINGS[key].did + kept_to(narrow, THINGS["notes"], 1)
    on = stats_period.day_words(day)
    if ask.since:
        text = f"{'No days' if not ago else '1 day' if ago == 1 else f'{ago:,} days'} since you last {did}, on {on}."
    else:
        text = f"You {ask.op} {did} on {on}, {_ago(day, desk.today)}."
    title = _name_of(item, desk)
    text += f" It is \u201c{title}\u201d." if title else ""
    at = opens(key, Period(day, day, "day"), narrow)
    return Counted(ask.op, text, [{"label": on, "count": ago, "opens": at}], value=ago if ask.since else None, opens=at)


def _next_due(ask: Ask, desk: Desk) -> Counted:
    """The first reminder still to come."""
    coming = [item for item in desk.items("reminders_waiting", None) if item.at and item.at >= desk.now]
    late = desk.count("reminders_overdue", None)
    behind = f" {late:,} {'is' if late == 1 else 'are'} overdue." if late else ""
    if not coming:
        return _one("next", f"No reminder is still to come.{behind}", "reminders_open", None, Narrow(), late)
    item = min(coming, key=lambda one: one.at)
    day = item.at.date()
    on = {0: "today", 1: "tomorrow"}.get((day - desk.today).days) or f"on {stats_period.day_words(day)}"
    at = opens("reminders_waiting", stats_period.ahead(day, day), Narrow())
    return Counted("next", f"Your next reminder is {on}: \u201c{item.title}\u201d.{behind}", [{"label": stats_period.day_words(day), "count": 1, "opens": at}], opens=at)


def _name_of(item: Item, desk: Desk) -> str:
    if item.kind == "note":
        return titles([item], desk)[0]
    return "" if item.kind == "link" else item.title


def titles(found: list[Item], desk: Desk) -> list[str]:
    """Each item's name, the notes' read only for the ones shown, and once for as long as the book they are in stands."""
    from sqlalchemy import select  # noqa: PLC0415

    from tessellate.ai.study import note_title  # noqa: PLC0415
    from tessellate.core.database import Entry  # noqa: PLC0415

    wanted = {item.id if item.kind == "note" else item.note for item in found if item.kind in ("note", "link")} | {int(item.title) for item in found if item.kind == "link"}
    named = desk.book.titles
    if unread := wanted - named.keys():
        named.update({ident: note_title(content) for ident, content in desk.session.execute(select(Entry.id, Entry.content).where(Entry.id.in_(unread)))})
    return [
        named.get(item.id, "") if item.kind == "note" else f"{named.get(item.note, '')} and {named.get(int(item.title), '')}" if item.kind == "link" else item.title
        for item in found
    ]


def _longest(ask: Ask, desk: Desk) -> Counted:
    linked = ask.things[0] == "linked"
    key, narrow = "linked" if linked else "notes", ask.narrows[0]
    found = desk.items(key, ask.period, narrow)
    if not found:
        return _none(ask, desk, "notes")
    item = (min if ask.least else max)(found, key=lambda one: (one.weight, -one.id))
    lead = "most linked" if linked else "shortest" if ask.least else "longest"
    unit = ("link" if linked else "word") + ("" if item.weight == 1 else "s")
    text = f"Your {lead} note{kept_to(narrow, THINGS['notes'], 1)}{desk.when(ask.period)} is \u201c{_name_of(item, desk)}\u201d, {item.weight:,} {unit}."
    return Counted("longest", text, [{"label": unit, "count": item.weight, "opens": {"kind": "note", "id": item.id}}], opens={"kind": "note", "id": item.id})


def _why(ask: Ask, desk: Desk) -> Counted:
    """Why a count is what it is: what it is made of and what it was before. The counts, and no reason made up."""
    key, narrow, period = ask.things[0], ask.narrows[0], ask.period
    n = desk.count(key, period, narrow)
    text = f"{sentence(desk, key, period, narrow, n)}"
    back = period.before() if period else None
    if back:
        text += f", against {_n(key, desk.count(key, back, narrow))} {_against(period, desk)}"
    text += "."
    by = "tag" if narrow.category else "category"
    bars = _bars(replace(ask, by=by), desk) if THINGS[key].noted and n else []
    if bars:
        text += f" By {by}: " + ", ".join(f"{bar.label} {_n(key, bar.value)}" for bar in bars[:6]) + "."
    text += " These are the counts it is made of; the notes hold the reason."
    return Counted("why", text, _facts(key, bars) or [{"label": THINGS[key].many, "count": n, "opens": opens(key, period, narrow)}], value=n,
                   opens=opens(key, period, narrow) if n else None, chart=_chart(replace(ask, by=by), bars, _heading(replace(ask, by=by), desk)) if bars else None)


def _against(period: Period, desk: Desk) -> str:
    said = stats_period.against_words(period, desk.today, desk.first_day)
    if period.grain == "day":
        return said if said == "yesterday" else f"on {said}"
    return said if said == "last week" else f"in {said}"


_SUMMED = ("notes", "words", "reminders_done", "documents", "links", "pictures")


def _summary(ask: Ask, desk: Desk) -> Counted:
    period = ask.period
    counts = {key: n for key in _SUMMED if (n := desk.count(key, period)) or key in ("notes", "words")}
    said = [amount(THINGS[key], n) + (" finished" if key == "reminders_done" else "") for key, n in counts.items()]
    name = _whole_said(period, desk) + ("" if period.whole else " so far") if period else "all of it"
    text = f"{name[0].upper() + name[1:]}: {', '.join(said)}."
    tags = stats_group.grouped(desk.book, desk.session, "notes", period or stats_period.named("all", desk.today), Narrow(), "tag")
    if tags and tags[0].value >= 3:  # a tag on one or two notes is not a finding
        text += f" Most used tag: {tags[0].label} ({amount(THINGS['notes'], tags[0].value)})."
    back = period.before() if period else None
    if back:
        text += _than_before(counts["notes"] - desk.count("notes", back), _against(period, desk))
    facts = [{"label": THINGS[key].many, "count": n, "opens": opens(key, period)} for key, n in counts.items()]
    return Counted("summary", text, facts, value=counts["notes"], opens=facts[0]["opens"] if counts["notes"] else None)


def _than_before(gap: int, back: str) -> str:
    if not gap:
        return f" That is as many notes as {back}."
    return f" That is {abs(gap):,} {THINGS['notes'].noun(abs(gap))} {'more' if gap > 0 else 'fewer'} than {back}."


def _size(ask: Ask, desk: Desk) -> Counted:
    key = ask.things[0] if ask.things[0] in ("pictures", "files", "recordings") else "storage"
    found = desk.items(key, ask.period, ask.narrows[0])
    n = sum(item.weight for item in found)
    whose = "Your pictures, files and recordings" if key == "storage" else f"Your {THINGS[key].many}"
    return _one("size", f"{whose} take {size(n)}{desk.when(ask.period)}.", key, ask.period, ask.narrows[0], n, "bytes")


_SAY: dict[str, Callable[[Ask, Desk], Counted]] = {
    "count": _count, "group": _group, "end": _end, "compare": _compare, "average": _average, "share": _share, "streak": _streak,
    "last": _last, "first": _last, "longest": _longest, "why": _why, "summary": _summary, "size": _size, "next": _next_due,
}


# --- what to ask next -------------------------------------------------------------------


def _next(ask: Ask, desk: Desk, said: Counted) -> list[Ask]:
    """Two or three questions that go on from this one and have an answer here."""
    key, plain = ask.things[0], replace(ask, op="count", by="", per="", least=False, since=False, periods=ask.periods[:1], narrows=ask.narrows[:1], yes_no=False)
    fits: list[Ask] = []
    back = stats_period.unit_before(ask.period) if ask.period else None
    if ask.op not in ("count", "why", "summary"):
        fits.append(plain)
    if ask.op == "count" and back and "between" not in desk.when(back):
        fits.append(replace(plain, op="compare", periods=(ask.period, back)))
    split = {"category": THINGS[key].noted and not ask.narrows[0].category, "month": _months(ask.period)}
    fits += [replace(plain, op="group", by=by) for by, fit in split.items() if fit and by not in (ask.by, ask.per)]
    if ask.by != "weekday":
        fits.append(replace(plain, op="end", by="weekday"))
    if key == "notes":
        fits += [replace(plain, things=("words",)), replace(plain, op="longest")]
    return [one for one in fits if one != ask and _worth(one, desk)][:3]


def _months(period: Period | None) -> bool:
    """Whether there are months in it to count by."""
    return not period or not period.first or not period.last or (period.last - period.first).days > 62


def _worth(ask: Ask, desk: Desk) -> bool:
    found = desk.items(ask.things[0], ask.period, ask.narrows[0])
    return len(found) > (2 if ask.op in ("group", "end", "compare", "longest") else 0) and ask.things[0] != "storage"


def _as_kept(narrow: Narrow, book: Book, session: Session) -> Narrow:
    """The word as the notes write it; a tag where notes wear it and none says it ("notes about seeds")."""
    if not narrow.word:
        return narrow
    worn = "" if narrow.tag or book.saying(narrow.word, session) else next((tag for one in book.facts.values() for tag in one.tags if tag.lower().removesuffix("s") == narrow.word.lower().removesuffix("s")), "")
    return replace(narrow, word="", tag=worn) if worn else replace(narrow, word=book.written(narrow.word, session))


def _as_filed(asked: str, narrow: Narrow, book: Book) -> Narrow:
    """"How often do I write about baking" is of the notes titled or tagged baking, as Chat counts them
    (L-general-4805). With none filed so, the notes that mention it are counted."""
    low = asked.lower()
    if not narrow.word or not re.search(r"\bhow (?:often|frequently)\b", low) or "mention" in low:
        return narrow
    return replace(narrow, word="", filed=narrow.word) if any(one.filed_as(narrow.word) for one in book.facts.values()) else narrow


def reply(asked: str, session: Session, now: datetime, first_day: int = 0, before: str = "") -> tuple[Ask | Miss | None, Counted | None]:
    """One question read and answered from the notebook's lists: what the Statistics page and Chat both call, so the
    two give one number. `before` is the last answer's `asked`. The second is None where this reader has no answer."""
    from tessellate.ai import notebook_stats

    if notebook_stats.of_the_calendar(asked):
        return None, None
    now = clock.on_users_zone(now)
    book = stats_book.book(session, now)
    earlier = stats_read.read(before, book, now, first_day) if before else None
    ask = stats_read.read(asked, book, now, first_day, earlier if isinstance(earlier, Ask) else None)
    if isinstance(ask, Ask):
        ask = replace(ask, narrows=tuple(_as_filed(asked, _as_kept(one, book, session), book) for one in ask.narrows))
        return ask, answer(ask, book, session, now, first_day)
    return ask, misread(ask, book, session, now, first_day) if ask else None


#: What Chat hands to this reader when the question does not say "how many": each asks for a number in its own words.
_ASKS_A_NUMBER = frozenset("compare average share streak end longest size".split())


def _chat_says(ask: Ask, asked: str, by_name: bool) -> bool:
    """The counts Chat has a sentence of its own for, with the notes it is of under it: the notes that mention one word,
    the notes under one name (`by_name`: "how many recipes have I saved" names a few of them), the run of days, and the
    whole notebook by category or tag. The number is this one (`test_stats_chat_alike_1222`)."""
    if ask.op == "end" and ask.by == "tag" and re.search(r"\babout most\b", asked.lower()):
        return True
    narrow = ask.narrows[0]
    if ask.period or len(ask.narrows) > 1 or ask.op != "streak" and ask.things != ("notes",):
        return False
    if ask.op == "count":
        return narrow == Narrow(word=narrow.word) if narrow.word else by_name and narrow in (Narrow(category=narrow.category), Narrow(tag=narrow.tag))
    if narrow != Narrow():
        return False
    return ask.op in ("longest", "streak") or ask.op in ("group", "end") and ask.by in ("category", "tag") and not ask.least


def _called(ask: Ask, session: Session, now: datetime) -> bool:
    """A person some note mentions by another name: Chat's own sentence counts the notes that say this one."""
    word = ask.narrows[0].word
    return ask.op == "count" and bool(word) and stats_book.book(session, clock.on_users_zone(now)).called(word, session)


def _for_the_notes(ask: Ask, asked: str, said: Counted | None) -> bool:
    """Asked of what the notes say: "what do I know about garden and work" and "compare November and October" are not
    how many there are of each, and a name no reader has filed yet is still in the words, which Chat reads."""
    low = asked.lower()
    if ask.op == "compare" and not ask.plain:
        found = stats_words.COMPARE.search(low)
        #: "Compare my notes on Lisbon and Porto" is of the notes; which is there more of, or June against July, is a count.
        counted = found and (found["more"] or found["fewer"] or len(ask.periods) > 1)
        return not (counted and (stats_words.THING.search(low) or stats_words.WRITING.search(low)))
    if ask.narrows[0] != Narrow() and re.search(r"\bhow (?:often|frequently)\b", low):
        return True  # "how often do I write about baking": Chat counts the notes titled or tagged so, with their days
    if ask.since:  # "how many days since the meeting with Priya": the day a note tells of, not the day of the note
        return not (stats_words.THING.search(low) or stats_words.WRITING.search(low) or re.search(r"\b(?:since|did) i\b", low))
    return ask.by in ("person", "place") and not (said and said.value)


def for_chat(asked: str, session: Session, now: datetime, first_day: int = 0, by_name: bool = False) -> Counted | None:
    """The counted answer Chat gives, None where the question is not for a number: "what are my tags" is answered with
    the tags, "summarise my week" with the week's notes."""
    from tessellate.ai import meetings_when

    #: Meetings are counted by the day each one is, not by when its note was written (L-chat-9200).
    if not stats_read.asks_a_number(asked) or meetings_when.answer(session, asked):
        return None
    ask, said = reply(asked, session, now, first_day)
    if not isinstance(ask, Ask) or not (ask.plain or ask.since or ask.op in _ASKS_A_NUMBER) or _chat_says(ask, asked, by_name) and not _called(ask, session, now):
        return None
    return None if _for_the_notes(ask, asked, said) else said


_A_NUMBER = re.compile(r"(?<![\w.,])\d[\d,]*(?![\w])")
_NOTHING = re.compile(r"\b(?:no|none|nothing|never)\b", re.I)


def states(text: str, n: int) -> bool:
    """Whether `text` holds the count `n`, in digits or in words."""
    said = {int(found.replace(",", "")) for found in _A_NUMBER.findall(text) if found.strip(",")}
    #: Within the sentence only: "Three reminders in June." heads a list of what was due then, and counts nothing finished.
    said |= {COUNT_NUMBER_WORDS[word] for word in re.findall(r"(?<=\s)[a-z]+", text) if word in COUNT_NUMBER_WORDS}
    return n in said or not n and bool(_NOTHING.search(text))


def _named(said: str, book: Book) -> Narrow:
    """A name a refused question held, as what its notes are kept to."""
    facts = book.facts.values()
    if any(said in one.tags for one in facts):
        return Narrow(tag=said)
    return Narrow(category=said) if any(said == one.category for one in facts) else Narrow(word=said)


_CAN = "I count notes, words, tags, categories, links, reminders, goals, documents and files, by any day, category or tag."


def misread(miss: Miss, book: Book, session: Session, now: datetime, first_day: int = 0) -> Counted:
    """No number: what was not read, and the nearest thing that can be counted."""
    said = " ".join(miss.words)
    tried = Ask()
    if miss.why == "ahead":
        text = "Those days are still to come. I count what is in this notebook now, and reminders that fall due."
    elif miss.why in ("tag", "category"):
        text = f"No {miss.why} here is called \u201c{said}\u201d."
        tried = Ask(op="group", by=miss.why)
    elif miss.why == "amount":
        text = "I count what is in this notebook, not the amounts written in its notes. Chat can look for those."
        tried = Ask(narrows=(_named(said, book),)) if said else tried
    elif miss.why == "kept":
        text = f"{said.capitalize()} have no category, tag or words of their own here, so I count them by day only."
    elif miss.why == "alone":
        text = "There is no question before that one to go on from."
    elif miss.why == "ranked":
        text = "I count how many words there are, not which ones. Tags, categories and people I can put in order."
        tried = Ask(op="end", by="tag")
    elif said:
        #: Of the words not read, the one the notes say; "next" and "delete" are nothing to look for.
        word = next((one for one in miss.words if book.saying(one, session)), "")
        text = f"I did not read \u201c{word or miss.words[0]}\u201d there. {_CAN}"
        tried = Ask(narrows=(Narrow(word=word),)) if word else tried
    else:
        text = _CAN
    try_next = [question(one, now.date(), first_day) for one in (tried, Ask(op="end", by="month")) if one != Ask()]
    return Counted("none", text, next=try_next)
