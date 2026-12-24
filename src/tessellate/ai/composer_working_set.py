"""The last answer's lines are the working set for the turn after it (L-chat-738, decision 75: model on and off
read the same lines). "Which is newest", "sort them by date", "how many of them are about golf", "total them",
"the second one", "compare them" run over those lines, with no search of the notes first."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_shown, composer_working_table, fact_check
from tessellate.ai.composer_study_base import Ctx, Reply
from tessellate.core import request_words
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.core.calendar_words import MONTHS_SHORT_LOWER

_MONTHS = {name: n for n, name in enumerate(MONTHS_SHORT_LOWER, 1)}
_DAY_FIRST = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)? (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
_MONTH_FIRST = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (\d{1,2})(?:st|nd|rd|th)?\b", re.I)
#: A sentence that only says where the answer came from, or how it was made ("The model stopped ..."), is no row.
_ATTRIBUTION = re.compile(r"^(?:from|that comes|this comes|that is in|it comes|that is from)\b|^i count\b|^the model stopped before\b|^(?:the )?search by meaning is\b", re.I)
_FROM_NOTE = re.compile(r",? (?:from|in|as) your [^.]{0,60}? note(?: has it)?(?=\.?$)", re.I)
_LEAD_IN = re.compile(r"^(?:also:?|you wrote:?|this is what you wrote:?|you wrote down:?)\s*", re.I)
_MONEY = re.compile(r"([$£€])\s?(\d[\d,]*(?:\.\d+)?)")
_ORD = {"first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4, "last": -1}
_SORT = re.compile(rf"{request_words.SET_LEAD}(?:sort|order|rank|list) (?:them|these|those|it)(?: (?:by|in order of|in) (?:the )?(?:date|day|time|when))?\W*$", re.I)
_WHICH = re.compile(rf"{request_words.SET_LEAD}which (?:one )?(?:is|was)(?: the)? (?P<w>earliest|oldest|soonest|next|newest|most recent|latest|furthest)(?: one)?\W*$", re.I)
_HOW_MANY = re.compile(rf"{request_words.SET_LEAD}how many (?:of (?:them|those|these) |are there |is there )?(?:(?:are|is|do|mention) )?(?:(?:about|on|for|with|mention(?:s|ing)?|say|says) )?(?P<x>[\w' -]{{0,40}}?)\W*$", re.I)
_TOTAL = re.compile(rf"{request_words.SET_LEAD}(?:total|sum|add up) (?:them|those|these|it)(?: up)?\W*$|{request_words.SET_LEAD}what(?:'s| is) the total\W*$", re.I)
_COMPARE = re.compile(rf"{request_words.SET_LEAD}compare (?:them|those|these)\W*$", re.I)
_NTH = re.compile(rf"{request_words.SET_LEAD}(?:which (?:one )?is |what(?:'s| is) )?(?:the )?(?P<n>first|second|third|fourth|fifth|last)(?: one)?\W*$", re.I)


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
            if len(part.split()) >= 3 and not _ATTRIBUTION.search(part) and part not in found:
                found.append(part)
    return found


_PICKED = re.compile(r"^The (?:first|second|third|fourth|fifth|last) one: ")


def _said_rows(turn: dict) -> list[str]:
    """A turn's rows; none when all it said is that nothing was found ("I couldn't find anything on kites. Which note
    might it be in?"): "the second one" is not the question it asked back."""
    found = rows(str(turn.get("answer") or ""))
    return [] if fact_check.says_nothing_found(" ".join(found), str(turn.get("question") or "")) else found


def listed_turn(ctx: Ctx) -> dict:
    """The latest turn whose answer listed lines: a turn that picked one of them ("the second one") leaves the list as the set."""
    for turn in reversed(ctx.history or []):
        said = str(turn.get("answer") or "")
        if not _PICKED.match(said) and len(_said_rows(turn)) >= 2:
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
    amounts = [(s, float(n.replace(",", ""))) for r in items for s, n in _MONEY.findall(r)]
    if not amounts:
        return Reply("There are no amounts in the lines of my last answer.")
    if len({s for s, _ in amounts}) != 1:
        return None
    total = sum(v for _, v in amounts)
    return Reply(f"{len(amounts)} amounts add up to {amounts[0][0]}{total:,.2f}".replace(".00", "") + ".")


def _nth(ctx: Ctx, turn: dict, items: list[str], said: str) -> Reply | None:
    if _ORD[said] >= len(items) or _notes_shown(ctx, turn):
        return None
    return Reply(f"The {said} one: {items[_ORD[said]]}")


def answer(ctx: Ctx) -> Reply | None:
    """The reply to a question about the lines the last answer gave, or None when the ask is not one."""
    asked = " ".join((ctx.asked or ctx.question or "").split())
    if ctx.history and (tabled := composer_working_table.answer(composer_working_table.latest(ctx.history, ctx.last_answer), asked)) is not None:
        return tabled
    listed = listed_turn(ctx)
    items = _said_rows(listed)
    if len(items) < 2 or not ctx.history:
        return None
    today = ctx.now.date()
    if _SORT.match(asked):
        return _sorted(items, today)
    if found := _WHICH.match(asked):
        return _pick(items, today, found["w"].lower())
    if _TOTAL.match(asked):
        return _total(items)
    if _COMPARE.match(asked):
        return Reply(f"My last answer gave {len(items)} lines:\n{_list(items)}")
    if found := _NTH.match(asked):
        return _nth(ctx, listed, items, found["n"].lower())
    if (found := _HOW_MANY.match(asked)) and re.search(r"\bof (?:them|those|these)\b|\bthere\b", asked, re.I):
        return _count(items, found["x"])
    return None
