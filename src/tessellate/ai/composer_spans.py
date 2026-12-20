"""A day and a span of days said as words ("3 March", "on 8 October", "due 21 to 23 December"), moved out of
composer_digest_sentences.py (L-chat-735: a reminder's span is its due days, never its writing days)."""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_ask, composer_item_words


def day(d: date | None, today: date) -> str:
    if d is None:
        return "an undated day"
    month = composer_ask._MONTHS[d.month - 1]
    return f"{d.day} {month}" if d.year == today.year else f"{d.day} {month} {d.year}"


def span(views: list[object], today: date) -> str:
    if due := composer_item_words.due_span(views, today, day):
        return due
    days = sorted(v.written for v in views if v.written)
    if not days:
        return "undated"
    first, last = days[0], days[-1]
    if first == last:
        return "all from today" if first == today else f"on {day(first, today)}"
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day} to {day(last, today)}"
    return f"{day(first, today)} to {day(last, today)}"
