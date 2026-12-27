"""The last answer's lines are the working set for the turn after it (L-chat-738, decision 75: model on and off
read the same lines). "Which is newest", "sort them by date", "how many of them are about golf", "total them",
"the second one", "compare them" run over those lines, with no search of the notes first."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from tessellate.ai import composer_shown, composer_working_table, fact_check, composer_line_figures, realise
from tessellate.ai.composer_study_base import Ctx, Reply
from tessellate.core import request_words
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.core.calendar_words import MONTHS_SHORT_LOWER

_MONTHS = {name: n for n, name in enumerate(MONTHS_SHORT_LOWER, 1)}
_DAY_FIRST = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)? (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
_MONTH_FIRST = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (\d{1,2})(?:st|nd|rd|th)?\b", re.I)
#: A sentence that only says where the answer came from, or how it was made ("The model stopped ..."), is no row.
_ATTRIBUTION = re.compile(r"^(?:from|that comes|this comes|that is in|it comes|that is from)\b|^i count\b|^the model stopped before\b|^(?:the )?search by meaning is\b", re.I)
#: "I found two notes about “running”." counts the lines under it, and "It's your only note on that so far." counts none: no line of either.
_COUNTED = re.compile(r"^(?:i found|you have|there are|here are) [\w-]+ notes?\b|^(?:it's|it is|this is|that is|that's) (?:the|your) only note on\b", re.I)
_LISTED_NOTE = re.compile(r"^- .*?(?P<link>\[[^\]\n]+\]\(#/notes/(?P<id>\d+)\)).*$", re.M)
_FROM_NOTE = re.compile(r",? (?:from|in|as) your [^.]{0,60}? note(?: has it)?(?=\.?$)", re.I)
_LEAD_IN = re.compile(r"^(?:also:?|you wrote:?|this is what you wrote:?|you wrote down:?)\s*", re.I)
_ORD = {"first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4, "last": -1}
_SORT = re.compile(rf"{request_words.SET_LEAD}(?:sort|order|rank|list) (?:them|these|those|it)(?: (?:by|in order of|in) (?:the )?(?:date|day|time|when))?\W*$", re.I)
#: A list of notes goes in any order a note has: its words, or its name.
_SORT_BY = re.compile(rf"{request_words.SET_LEAD}(?:sort|order|rank|arrange) (?:them|these|those|it) (?:by (?P<how>words?|word count|length|size|title|name)|(?P<az>alphabetically|a to z))\W*$", re.I)
_WHICH = re.compile(rf"{request_words.SET_LEAD}which (?:one )?(?:is|was)(?: the)? (?P<w>earliest|oldest|soonest|next|newest|most recent|latest|furthest)(?: one)?\W*$", re.I)
_HOW_MANY = re.compile(rf"{request_words.SET_LEAD}how many (?:of (?:them|those|these) |are there |is there )?(?:(?:are|is|do|mention) )?(?:(?:about|on|for|with|mention(?:s|ing)?|say|says) )?(?P<x>[\w' -]{{0,40}}?)\W*$", re.I)
_OVER = re.compile(
    rf"{request_words.SET_LEAD}how many (?:of (?:them|those|these) )?(?:are |is |costs? |were |was |go |went )?"
    r"(?P<way>over|above|more than|longer than|at least|under|below|less than|shorter than|cheaper than|at most) (?P<sign>[$£€])?(?P<n>\d[\d,]*(?:\.\d+)?) ?(?P<unit>[a-z]+)?\W*$", re.I)
_WAYS = {"over": "o", "above": "o", "more than": "o", "longer than": "o", "at least": "ge", "under": "u", "below": "u", "less than": "u", "shorter than": "u",
         "cheaper than": "u", "at most": "le"}
#: How a typed unit names one of the lines' ("minutes" is their time).
_UNIT_WORDS = {"time": "min", "km": "k", "mi": "mi", "$": "dollar", "£": "pound", "€": "euro"}
_MOST = re.compile(rf"{request_words.SET_LEAD}(?:which|what)(?: one| of (?:them|those|these))?(?:'s| is| was| costs?| were)?(?: the)? (?P<w>{'|'.join(composer_line_figures.WORDS)})(?: one| of (?:them|those|these))?\W*$", re.I)
_TOTAL = re.compile(rf"{request_words.SET_LEAD}(?:total|sum|add up) (?:them|those|these|it)(?: up)?\W*$|{request_words.SET_LEAD}what(?:'s| is) the total\W*$"
                    rf"|{request_words.SET_LEAD}how (?:much|far|long) (?:is (?:it|that) )?(?:in total|altogether|all up|in all)\W*$", re.I)
_MEAN = re.compile(rf"{request_words.SET_LEAD}(?:(?:what(?:'s| is) )?(?:the |their )?average|average (?:them|those|these))\W*$", re.I)
#: "What's that a year" over amounts said by the week or month: the total times how many of them a year holds.
_YEARLY = re.compile(rf"{request_words.SET_LEAD}(?:(?:what(?:'s| is) (?:that|it|the total)|how much is (?:that|it)) )(?:a|per|each) year\W*$", re.I)
_PER_YEAR = {"week": 52, "fortnight": 26, "month": 12, "quarter": 4}
_PER = re.compile(r"\b(?:a|per|each) (week|fortnight|month|quarter)\b", re.I)
_COMPARE = re.compile(rf"{request_words.SET_LEAD}compare (?:them|those|these)\W*$", re.I)
_NTH = re.compile(rf"{request_words.SET_LEAD}(?:which (?:one )?is |what(?:'s| is) )?(?:the )?(?P<n>first|second|third|fourth|fifth|last)(?: one)?\W*$", re.I)


@dataclass(frozen=True)
class _Turn:
    ctx: Ctx
    listed: dict
    items: list[str]
    today: date


#: An answer that opens in the app's own voice is a sentence, not a line of the notes.
_APP_VOICE = re.compile(r"\s*(?:I|From|Nothing|There|Your?|Sorry|That|This|Hmm|No)\b")
_LIST_LINE = re.compile(r"(?m)^[ \t]*(?:[-*]|\d+\.) ")


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\[([^\]]+)\]\([^)]*\)|[*_`]", lambda m: m.group(1) or "", text)).strip()


def rows(answer: str) -> list[str]:
    """The sentences an answer said about the notes, without the words saying where they came from."""
    found = []
    lines = [line for line in re.split(r"\n+", answer or "") if line.strip()]
    for at, line in enumerate(lines):
        #: "You have one note tagged goal, 2 January:" introduces the lines under it; it is not one of them.
        if line.rstrip().endswith(":") and at < len(lines) - 1:
            continue
        for part in re.split(SENTENCE_END + r"\s+(?=[A-Z“\"])", _plain(line)):
            part = _FROM_NOTE.sub("", _LEAD_IN.sub("", part.strip(" -•“”\"")).strip().rstrip(".")).strip()
            part += "" if part.endswith(("?", "!")) else "."
            if len(part.split()) >= 3 and not _ATTRIBUTION.search(part) and not (_COUNTED.search(part) and len(lines) > 1) and part not in found:
                found.append(part)
    return found


#: What a turn over the lines says of them: that turn is no new list, so "sort them" still means the list before it.
_OF_THE_LINES = re.compile(r"\bThat is the [a-z ]+ of the \d+\b|\bamounts add up to\b|^None of those \d+ |^Together they come to\b|^The average of the \d+ is\b|^[$£€]?[\d,.]+ a year: ")
_PICKED = re.compile(r"^(?:The (?:first|second|third|fourth|fifth|last) one|There is only the one): ")


def _said_rows(turn: dict) -> list[str]:
    """A turn's rows; none when all it said is that nothing was found ("I couldn't find anything on kites. Which note
    might it be in?"): "the second one" is not the question it asked back."""
    found = rows(str(turn.get("answer") or ""))
    return [] if fact_check.says_nothing_found(" ".join(found), str(turn.get("question") or "")) else found


def listed_turn(ctx: Ctx) -> dict:
    """The latest turn whose answer listed lines: a turn that picked one of them ("the second one") leaves the list as the set."""
    for turn in reversed(ctx.history or []):
        said = str(turn.get("answer") or "")
        if not _PICKED.match(said) and not (_OF_THE_LINES.search(said) and "\n- " not in said) and len(_said_rows(turn)) >= 2:
            return turn
    return {"question": (ctx.history or [{}])[-1].get("question"), "answer": ctx.last_answer or ""}


def _notes_shown(ctx: Ctx, turn: dict) -> bool:
    """Whether "the first one" counts the notes the turn showed, or its checklist's items, not its sentences: "You have
    four notes about harbor." is no first one. The note and item readers bind those (L-chat-2424)."""
    frame = turn.get("frame") if isinstance(turn.get("frame"), dict) else {}
    several = max(len(set(frame.get("note_ids") or [])), len(turn.get("objects") or [])) > 1
    return several or composer_shown.item_of_list(ctx.asked or ctx.question or "", ctx.history)


def when(row: str, today: date) -> date | None:
    """The day a row names: the next such day within a year back to a year ahead of today."""
    day = _DAY_FIRST.search(row)
    month = _MONTH_FIRST.search(row) if not day else None
    if not (day or month):
        return None
    d, m = (int(day[1]), _MONTHS[day[2][:3].lower()]) if day else (int(month[2]), _MONTHS[month[1][:3].lower()])
    try:
        found = date(today.year, m, d)
    except ValueError:
        return None
    return date(today.year + 1, m, d) if (today - found).days > 200 else found


def _list(items: list[str]) -> str:
    return "\n".join(f"- {r}" for r in items)


def _written(ctx: Ctx, turn: dict) -> dict[str, date]:
    """Each line of a list of notes with the day its note was written, for lines that name no day themselves."""
    made = {n.get("id"): str(n.get("created_at") or "")[:10] for n in ctx.notes}
    out = {}
    for found in _LISTED_NOTE.finditer(str(turn.get("answer") or "")):
        if (row := rows(found[0])) and (day := made.get(int(found["id"]))):
            out[row[0]] = date.fromisoformat(day)
    return out


def _by_note(ctx: Ctx, turn: dict, word: str) -> Reply | None:
    """"Which is newest", "sort them by date" over a list of notes whose lines give no day: by when each was written."""
    written = _written(ctx, turn)
    if len(written) < 2 or sum(bool(when(r, ctx.now.date())) for r in written) > 1:
        return None
    order = sorted(written.items(), key=lambda x: x[1])
    links = {rows(m[0])[0]: m["link"] for m in _LISTED_NOTE.finditer(str(turn.get("answer") or "")) if rows(m[0])}
    if not word:
        listed = "\n".join(f"- {links[r]}, {realise.day_and_month(d)}" for r, d in order)
        return Reply(f"By the day you wrote them, earliest first:\n{listed}")
    row, day = order[0 if word in ("oldest", "earliest") else -1]
    return Reply(f"{links[row]}, written {realise.day_and_month(day)}. That is the {word} of the {len(order)}.")


def _by_words(ctx: Ctx, turn: dict, how: str) -> Reply | None:
    """"Sort them by words", "by title" over a list of notes: the notes shown, never the whole notebook."""
    held = {n.get("id"): str(n.get("content") or "") for n in ctx.notes}
    shown = [(m["link"], held[int(m["id"])]) for m in _LISTED_NOTE.finditer(str(turn.get("answer") or "")) if int(m["id"]) in held]
    if len(shown) < 2:
        return None
    if how in ("title", "name", ""):
        return Reply("By name:\n" + _list(sorted((link for link, _ in shown), key=lambda link: _plain(link).lower())))
    counted = sorted(((link, len(text.split())) for link, text in shown), key=lambda x: -x[1])
    return Reply("By length, longest first:\n" + _list([f"{link}, {n} {'word' if n == 1 else 'words'}" for link, n in counted]))


def _sorted(items: list[str], today: date) -> Reply | None:
    dated = sorted((r for r in items if when(r, today)), key=lambda r: when(r, today))
    if len(dated) < 2:
        return None
    return Reply(f"By date, earliest first:\n{_list(dated + [r for r in items if r not in dated])}")


def _pick(items: list[str], today: date, word: str) -> Reply | None:
    """Newest and most recent are the latest day that has come; latest, the furthest; oldest and earliest, the first; soonest, the next to come."""
    dated = [(when(r, today), r) for r in items if when(r, today)]
    if len(dated) < 2:
        return None
    came = [d for d in dated if d[0] <= today] or dated
    ahead = [d for d in dated if d[0] >= today] or dated
    day, row = {"newest": max(came), "most recent": max(came), "oldest": min(dated), "earliest": min(dated), "soonest": min(ahead), "next": min(ahead)}.get(word, max(dated))
    return Reply(f"{row} That is the {word} of the {len(dated)} dated lines.")


def _count(items: list[str], what: str) -> Reply | None:
    words = [w for w in re.findall(r"[a-z0-9]+", what.lower()) if w not in {"of", "them", "those", "these", "the", "a", "an", "there", "are", "is"}]
    if not words:
        return Reply(f"My last answer said {len(items)} lines.")
    hits = [r for r in items if all(w[:5] in r.lower() for w in words)]
    return Reply(f"{len(hits)} of those {len(items)} lines {'mentions' if len(hits) == 1 else 'mention'} {what.strip()}." + (f"\n{_list(hits)}" if hits else ""))


def _total(items: list[str]) -> Reply | None:
    units = composer_line_figures.by_unit(items)
    if not units:
        alone = sum(len(composer_line_figures.of(r)) for r in items)
        return Reply("Only one of those lines has an amount, so there is nothing to add it to." if alone == 1 else "There are no amounts in the lines of my last answer.")
    money = [u for u in units if u not in ("km", "mi", "time")]
    if len(money) > 1:
        return None
    if money:
        rows = units[money[0]]
        left = len(items) - len(rows)
        rest = f" {realise.count_word(left).capitalize()} of the lines {'has' if left == 1 else 'have'} no amount." if left else ""
        return Reply(f"{len(rows)} amounts add up to {composer_line_figures.said(sum(v for _, v in rows), money[0])}.{rest}")
    sums = [composer_line_figures.said(sum(v for _, v in rows), unit) for unit, rows in units.items()]
    return Reply(f"Together they come to {' in '.join(sums)}.")


def _mean(items: list[str]) -> Reply | None:
    """"Average?" over the lines: of each unit they share."""
    units = composer_line_figures.by_unit(items)
    said = [composer_line_figures.said(sum(v for _, v in rows) / len(rows), unit) for unit, rows in units.items()]
    counted = max((len(rows) for rows in units.values()), default=0)
    return Reply(f"The average of the {counted} is {' in '.join(said)}.") if said else None


def averages(question: str, history: list[dict] | None, now) -> bool:  # noqa: ANN001
    """Whether "average?" is of the figures the last list gave, so the notebook's own averages are not read for it."""
    asked = " ".join((question or "").split())
    return bool(history and _MEAN.match(asked)) and _mean(_said_rows(listed_turn(Ctx(asked, [], now, history=history)))) is not None


def _yearly(items: list[str]) -> Reply | None:
    units = composer_line_figures.by_unit(items)
    pers = {found[1].lower() if (found := _PER.search(r)) else "" for r in items}
    if len(units) != 1 or len(pers) != 1 or not (times := _PER_YEAR.get(pers.pop())):
        return None
    unit, rows = next(iter(units.items()))
    each = sum(v for _, v in rows)
    return Reply(f"{composer_line_figures.said(each * times, unit)} a year: {composer_line_figures.said(each, unit)} times {times}.")


def _past(items: list[str], found: re.Match) -> Reply | None:
    """"How many of them are over 10": the lines whose figure is past the one named, never the ones that hold the words."""
    units = composer_line_figures.by_unit(items)
    said = (found["sign"] or found["unit"] or "").lower().rstrip("s")
    unit = next((u for u in units if said and (u == said or said.startswith(_UNIT_WORDS.get(u, "?")))), None if said else next(iter(units), None))
    if unit is None:
        return None
    line, way = float(found["n"].replace(",", "")) * (60 if unit == "time" else 1), found["way"].lower()
    held = [r for r, v in units[unit] if {"o": v > line, "u": v < line, "ge": v >= line, "le": v <= line}[_WAYS[way]]]
    shown = f"{way} {composer_line_figures.said(line, unit)}"
    if not held:
        return Reply(f"None of those {len(items)} is {shown}.")
    return Reply(f"{realise.count_word(len(held)).capitalize()} of those {len(items)} {'is' if len(held) == 1 else 'are'} {shown}:\n{_list(held)}")


def _most(items: list[str], word: str, today: date) -> Reply | None:
    """"Which is cheapest", "which was fastest": the line that wins, and by what."""
    weighed = composer_line_figures.measure(word, items)
    if weighed is None:
        return None
    rows, say, least = weighed
    if _runs_with_no_day(rows, items, word, today):
        return None
    best = (min if least else max)(v for _, v in rows)
    won = [r for r, v in rows if v == best]
    if len(won) > 1:
        return Reply(f"{realise.count_word(len(won)).capitalize()} are level at {say(best)}:\n{_list(won)}")
    others = sorted((v for _, v in rows if v != best), reverse=not least)
    told = say(best)
    by = f", at {told}" if told not in won[0] else ""
    return Reply(f"{won[0]} That is the {word} of the {len(rows)}{by}. The {'other' if len(others) == 1 else 'next'} is {say(others[0])}.")


def _runs_with_no_day(rows: list, items: list[str], word: str, today: date) -> bool:
    """"Which was faster" of two runs whose lines give no day: the two notes compared name each by its day."""
    return word.endswith("er") and len(rows) == 2 and "time" in composer_line_figures.by_unit(items) and not any(when(r, today) for r, _ in rows)


def _nth(ctx: Ctx, turn: dict, items: list[str], said: str) -> Reply | None:
    if _ORD[said] >= len(items) or _notes_shown(ctx, turn):
        return None
    return Reply(f"The {said} one: {items[_ORD[said]]}")


def _only(items: list[str], asked: str) -> Reply | None:
    """"Which is newest", "total them" after an answer of one line: it is the only one."""
    if len(items) != 1 or not (_WHICH.match(asked) or _MOST.match(asked) or _TOTAL.match(asked)):
        return None
    return Reply(f"There is only the one: {items[0]}")


def _which(turn: _Turn, found: re.Match) -> Reply | None:
    word = found["w"].lower()
    return (_by_note(turn.ctx, turn.listed, word) if word not in ("soonest", "next", "furthest") else None) or _pick(turn.items, turn.today, word)


def _of_them(turn: _Turn, found: re.Match) -> Reply | None:
    return _count(turn.items, found["x"]) if re.search(r"\bof (?:them|those|these)\b|\bthere\b", found[0], re.I) else None


#: Each ask over the lines, in the order they are read, with what answers it; one that cannot leaves the ask to the next.
_ASKS: tuple[tuple[re.Pattern, Callable[[_Turn, re.Match], Reply | None]], ...] = (
    (_SORT, lambda t, m: _by_note(t.ctx, t.listed, "") or _sorted(t.items, t.today)),
    (_SORT_BY, lambda t, m: _by_words(t.ctx, t.listed, (m["how"] or "").lower())),
    (_WHICH, _which),
    (_MOST, lambda t, m: _most(t.items, m["w"].lower(), t.today)),
    (_OVER, lambda t, m: _past(t.items, m)),
    (_TOTAL, lambda t, m: _total(t.items)),
    (_MEAN, lambda t, m: _mean(t.items)),
    (_YEARLY, lambda t, m: _yearly(t.items)),
    (_COMPARE, lambda t, m: Reply(f"My last answer gave {len(t.items)} lines:\n{_list(t.items)}")),
    (_NTH, lambda t, m: _nth(t.ctx, t.listed, t.items, m["n"].lower())),
    (_HOW_MANY, _of_them),
)


def _only_one(ctx: Ctx, asked: str) -> Reply | None:
    before = [t for t in reversed(ctx.history) if not _PICKED.match(str(t.get("answer") or ""))]
    shown = next(filter(_said_rows, before), {})
    #: "Here are your eight newest notes": the notes themselves are what "the oldest" is of, not that line.
    #: Only a list or a line of the notes is picked from: a refusal or a quoted note said in a sentence is not one thing of one.
    said = str(shown.get("answer") or "")
    spoken = not _LIST_LINE.search(said) and (_APP_VOICE.match(said) or "“" in said)
    return None if spoken or _notes_shown(ctx, shown) else _only(_said_rows(shown), asked)


def answer(ctx: Ctx) -> Reply | None:
    """The reply to a question about the lines the last answer gave, or None when the ask is not one."""
    if not ctx.history:
        return None
    asked = " ".join((ctx.asked or ctx.question or "").split())
    if (tabled := composer_working_table.answer(composer_working_table.latest(ctx.history, ctx.last_answer), asked)) is not None:
        return tabled
    listed = listed_turn(ctx)
    items = _said_rows(listed)
    if len(items) < 2:
        return _only_one(ctx, asked)
    turn = _Turn(ctx, listed, items, ctx.now.date())
    return next((said for shape, reader in _ASKS if (found := shape.match(asked)) and (said := reader(turn, found))), None)
