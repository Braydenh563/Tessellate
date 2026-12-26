"""What the Statistics page says in words: the answer its first lines are, and the line or two each part opens with
(owner, 2026-12-26: a page that answers a question, not a wall of numbers).

A sentence is a list of parts, a plain string or `{text, value, opens}`: a counted thing that opens what it counted, as
every figure does. Text a person wrote (a category's name) is a part's own text and never markup."""

from __future__ import annotations

from tessellate.ai import stats_period
from tessellate.ai.stats_book import THINGS, Narrow
from tessellate.ai.stats_period import ALL, Period
from tessellate.ai.stats_phrase import amount, opens
from tessellate.ai.stats_sheet import Sheet, began, share
from tessellate.ai.stats_words import DAY_PARTS
from tessellate.core.calendar_words import WEEKDAYS

Part = str | dict

#: Fewer notes than this by the hour or the weekday is a scatter of ones, not a habit.
ENOUGH = 8


def pressed(text: str, value: int, key: str, period: Period | None, narrow: Narrow = Narrow()) -> dict:
    return {"text": text, "value": value, "opens": opens(key, period, narrow)}


def _n(sheet: Sheet, key: str, period: Period | None = None, noun: str = "") -> dict:
    n = sheet.n(key, period=period)
    return pressed(amount(THINGS[noun or key], n), n, key, period or sheet.period)


def join(parts: list[Part]) -> list[Part]:
    """"a, b and c", over parts."""
    out: list[Part] = []
    for i, part in enumerate(parts):
        out += [", " if 0 < i < len(parts) - 1 else " and " if i else "", part]
    return [part for part in out if part]


def _when(sheet: Sheet) -> str:
    said = stats_period.words(sheet.period, sheet.desk.today, sheet.desk.first_day)
    return f" {said}" if said else ""


def lead(sheet: Sheet) -> list[Part]:
    """How much, against the days before, about what, and what was finished."""
    if not sheet.desk.book.all("notes"):
        return []
    whole = sheet.period.grain == ALL
    if not sheet.n("notes"):
        said: list[Part] = [f"You wrote nothing new{_when(sheet)}."]
        if sheet.back and sheet.n("notes", period=sheet.back):
            said += [" You wrote ", _n(sheet, "notes", sheet.back), f" {_against(sheet)}."]
        return said + _finished(sheet)
    counts = [_n(sheet, "notes"), _n(sheet, "words")]
    days = [" on ", _n(sheet, "days")] if sheet.days > 1 else []
    start = began(sheet.desk)
    since = f" since {stats_period.day_words(start)}" if whole and start else ""
    out = ["You have written " if whole else "You wrote ", *join(counts), *days, f"{since or _when(sheet)}"]
    return [*out, *_compared(sheet), ".", *_mostly(sheet), *_finished(sheet)]


def _against(sheet: Sheet) -> str:
    said = stats_period.against_words(sheet.period, sheet.desk.today, sheet.desk.first_day)
    return said if said[:3] in ("the", "yes", "las") else f"in {said}"


def _compared(sheet: Sheet) -> list[Part]:
    if not sheet.back:
        return []
    now, then = sheet.n("words"), sheet.n("words", period=sheet.back)
    said = stats_period.against_words(sheet.period, sheet.desk.today, sheet.desk.first_day)
    return [f", {'as much as' if now == then else 'more than' if now > then else 'less than'} {said}"]


def _mostly(sheet: Sheet) -> list[Part]:
    """The category most of it went to, where one stands out."""
    bars = sheet.bars("notes", "category")
    if len(bars) < 2 or bars[0].value < 2 or bars[0].value == bars[1].value:
        return []
    return [" Most went to ", pressed(bars[0].label, bars[0].value, "notes", sheet.period, bars[0].narrow), "."]


def _finished(sheet: Sheet) -> list[Part]:
    done = [_n(sheet, key) for key in ("reminders_done", "goals_done", "steps_done") if sheet.n(key)]
    return [" You finished ", *join(done), "."] if done else []


# --- the line each part of the page opens with ------------------------------------------


def when(sheet: Sheet) -> list[Part]:
    """The day of the week and the part of the day most is written on."""
    if len(sheet.notes()) < ENOUGH:
        return []
    out: list[Part] = []
    days = sheet.bars("notes", "weekday")
    top = max(days, key=lambda bar: bar.value)
    if sheet.days > 13 and [bar.value for bar in days].count(top.value) == 1:
        day = WEEKDAYS[top.narrow.weekdays[0]] if top.narrow.weekdays else top.label
        out += [f"Most often on a {day}, ", pressed(amount(THINGS["notes"], top.value), top.value, "notes", sheet.period, top.narrow), "."]
    held = sorted(((sheet.n("notes", Narrow(hours=hours)), part, hours) for part, hours in DAY_PARTS.items()), reverse=True)
    n, part, hours = held[0]
    if n > held[1][0]:
        out += [" " if out else "", f"Most is written {'at' if part == 'night' else 'in the'} {part}, ", pressed(amount(THINGS["notes"], n), n, "notes", sheet.period, Narrow(hours=hours)), "."]
    return [bit for bit in out if bit]


def subjects(sheet: Sheet) -> list[Part]:
    """What share the largest category has, and the tag used most."""
    bars, whole = sheet.bars("notes", "category"), sheet.n("notes")
    if len(bars) < 2:
        return []
    top = bars[0]
    out: list[Part] = [pressed(top.label, top.value, "notes", sheet.period, top.narrow), f" has {share(top.value, whole)}% of the notes."]
    tags = sheet.bars("notes", "tag")
    if tags and tags[0].value > 1:
        out += [" The tag used most is ", pressed(tags[0].label, tags[0].value, "notes", sheet.period, tags[0].narrow), f", on {amount(THINGS['notes'], tags[0].value)}."]
    return out


def connected(sheet: Sheet) -> list[Part]:
    """How much of the whole notebook is joined up, and how much hangs loose."""
    whole = stats_period.named(ALL, sheet.desk.today)
    notes, linked, loose = (sheet.n(key, period=whole) for key in ("notes", "linked", "loose"))
    if not notes:
        return []
    said: list[Part] = [_n(sheet, "linked", whole, "notes"), f", {share(linked, notes)}% of them all, {'has a link' if linked == 1 else 'have a link'} to another."]
    out: list[Part] = said if linked else ["No note has a link to another yet."]
    if loose:
        out += [" ", _n(sheet, "loose", whole, "notes"), f" {'has' if loose == 1 else 'have'} no link and no tag."]
    return out


def grew(sheet: Sheet, rows: dict[int, list[dict]]) -> list[Part]:
    """The category or tag that rose most, and the one that fell most, of the lists under it (`stats_page._moved`)."""
    out: list[Part] = []
    for way, words in ((1, ("More on ", "up from")), (-1, ("Less on ", "down from"))):
        if not (found := rows.get(way)):
            continue
        row = found[0]
        out += [" " if out else "", words[0], {"text": row["title"], "value": row["value"], "opens": row["opens"]}, f": {row['value']:,}, {words[1]} {row['before']:,}."]
    return [bit for bit in out if bit]


def finished(sheet: Sheet) -> list[Part]:
    """How much of it was on time, and what waits: how much was finished is in the page's first lines."""
    whole = stats_period.named(ALL, sheet.desk.today)
    done, timely = sheet.n("reminders_done"), sheet.n("reminders_on_time")
    out: list[Part] = []
    if done:
        every = "Every reminder was" if timely == done else f"Of {amount(THINGS['reminders_done'], done)}, "
        out = [every, " done on time."] if timely == done else [every, pressed(f"{timely:,}", timely, "reminders_on_time", sheet.period), f" {'was' if timely == 1 else 'were'} done on time."]
    ticked = sheet.n("tasks_done")
    if ticked:
        out += [" " if out else "", pressed(f"{ticked:,} task{'' if ticked == 1 else 's'}", ticked, "tasks_done", sheet.period), f" {'is' if ticked == 1 else 'are'} ticked in what you wrote."]
    late = sheet.n("reminders_overdue", period=whole)
    if late:
        out += [" " if out else "", _n(sheet, "reminders_overdue", whole), f" {'waits' if late == 1 else 'wait'}."]
    return [bit for bit in out if bit]

