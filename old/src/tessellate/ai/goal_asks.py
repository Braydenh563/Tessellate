"""What a goal sentence says beyond its name (L-chat-947): the target date in "start a goal to save 5000 by june", the
sentence-case title, and "how is my golf goal going" read as the goal's steps done and its date."""

from __future__ import annotations

import calendar
import re
from datetime import date

from tessellate.ai import realise
from tessellate.core.calendar_words import MONTHS, MONTHS_LOWER, MONTHS_SHORT_LOWER
from tessellate.core.lazyre import lazy_compile

_MONTHS = {m: i for names in (MONTHS_LOWER, MONTHS_SHORT_LOWER) for i, m in enumerate(names, 1)}
_MONTH = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + ")"
_BY = lazy_compile(rf"^(?P<name>.+?)\s+by\s+(?:the\s+end\s+of\s+|end\s+of\s+)?(?P<when>(?:\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?)?{_MONTH}(?:\s+\d{{1,2}}(?:st|nd|rd|th)?)?(?:,?\s+\d{{4}})?|\d{{4}}-\d{{2}}-\d{{2}})$", re.I)
_PROGRESS = lazy_compile(
    r"^(?:(?:please|pls|can you|could you)\s+)?(?:how(?:'s| is| are)\s+(?:my\s+|the\s+)?(?P<a>.+?)\s+(?:goal|gaol)\s+(?:go?ing|gong|coming along|doing|looking)"
    r"|how far (?:along )?(?:is|am i (?:on|with))\s+(?:my\s+|the\s+)?(?P<b>.+?)\s+goal"
    r"|(?:what(?:'s| is)\s+)?(?:the\s+)?progress (?:on|of|with)\s+(?:my\s+|the\s+)?(?P<c>.+?)\s+goal"
    r"|how am i doing (?:on|with)\s+(?:my\s+|the\s+)?(?P<d>.+?)\s+goal)\W*$", re.I)


def split_name(name: str) -> tuple[str, str]:
    """(the title in sentence case, the date words after "by") for a goal name; no date words give ""."""
    found = _BY.match(name.strip())
    said = found.group("name").strip() if found else name.strip()
    return (said[:1].upper() + said[1:]), (found.group("when").strip() if found else "")


def _on(year: int, month: int, day: int) -> date:
    return date(year, month, min(day or calendar.monthrange(year, month)[1], calendar.monthrange(year, month)[1]))


def target_date(words: str, today: date) -> str:
    """The ISO date `words` names: a month alone is its last day (this year, or next when it has passed), a day and month
    its day. "" when the words are no date."""
    low = words.lower().replace(",", " ")
    if iso := re.fullmatch(r"\d{4}-\d{2}-\d{2}", low.strip()):
        return iso.group(0)
    month = next((_MONTHS[w] for w in re.findall(r"[a-z]+", low) if w in _MONTHS), 0)
    if not month:
        return ""
    numbers = [int(n) for n in re.findall(r"\d+", re.sub(r"(?<=\d)(?:st|nd|rd|th)", "", low))]
    year = next((n for n in numbers if n >= 1000), 0)
    day = next((n for n in numbers if n < 32), 0)
    wanted = _on(year or today.year, month, day)
    return (_on(today.year + 1, month, day) if not year and wanted < today else wanted).isoformat()


def read_progress(said: str) -> dict | None:
    found = _PROGRESS.match(said)
    name = next((g for g in (found.group("a"), found.group("b"), found.group("c"), found.group("d")) if g), "") if found else ""
    return {"intent": "goal_progress", "goal": name.strip()} if name.strip() else None


def progress_line(session, goal) -> str:  # noqa: ANN001
    """"“Golf handicap”: 1 of 3 steps done, target 30 June 2026. Next: book a lesson."."""
    from tessellate.repo import goals

    items = goals.items_of(session, goal.id)
    done = sum(1 for i in items if i.done_at)
    title, part = goal.title[:50], "item" if goal.kind == "list" else "step"
    if goal.done_at:
        return f"The {goal.kind} “{title}” is finished ({done} of {len(items)} {part}s done)."
    head = f"The {goal.kind} “{title}” has {done} of {len(items)} {part}{'' if len(items) == 1 else 's'} done" if items else f"The {goal.kind} “{title}” has no {part}s yet"
    when = ""
    if goal.target_date:
        try:
            day = date.fromisoformat(goal.target_date)
            when = f", target {realise.localised_days(f'{day.day} {MONTHS[day.month - 1]} {day.year}')}"
        except ValueError:
            when = f", target {goal.target_date}"
    nxt = next((i.text for i in items if not i.done_at), "")
    return f"{head}{when}." + (f" Next: {nxt[:60]}." if nxt else "")
