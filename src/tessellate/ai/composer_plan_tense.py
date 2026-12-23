"""The tense words of a dated question, split from `composer_plan` (its file
size cap, L624): whether "14 November" is the day gone or the one to come."""

from __future__ import annotations

import re
from datetime import date, timedelta

from tessellate.ai import when as when_words
from tessellate.core.lazyre import lazy_compile

PAST_SAID = lazy_compile(r"\b(?:was|were|did|had|happened|wrote|made|went|saw|doing|done|been)\b", re.I)
#: "What do I have on the 17th", "what am I doing on the 17th" ask of days to
#: come, the present tense of a plan (2026-10-30 sweep: read as 17 October).
AHEAD_SAID = lazy_compile(r"\b(?:will|going to|coming|upcoming|due|next|ahead|deadlines?|remind(?:er|ers|me)?)\b|"
                         r"\b(?:am i|are we) (?:doing|up to)\b|\b(?:do i|do we) have\b|\bhave (?:i|we) got\b", re.I)
FUTURE_SAID = lazy_compile(r"\b(?:will|going to|coming|upcoming|next|ahead|remind(?:er|ers|me)?)\b", re.I)
MONTH_NAMED = lazy_compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)


def dated_phrase(phrase: str, low: str, today: date) -> tuple[date, date] | None:
    """The span of a time phrase. An explicit date ("14 August", "the 25th")
    that is already gone is the day just gone when the question looks back
    ("what was I doing on 2 August") and, with no tense said, when that is the
    nearer reading; "will", "due" or "coming" look ahead."""
    ahead = when_words.span(phrase, today, "future")
    if not ahead or not any(c.isdigit() for c in phrase) or ahead[2] != "day":
        return ahead[:2] if ahead else None
    gone = when_words.span(phrase, today, "past")
    if not gone or gone[1] >= today and gone != ahead:
        return ahead[:2]
    if PAST_SAID.search(low) and not AHEAD_SAID.search(low):
        return gone[:2]
    #: "what is due on 14 November" asked on 12 December: a day and month,
    #: with no word that says the future, is the nearer one (L-chat-472).
    named_month = MONTH_NAMED.search(phrase) and not FUTURE_SAID.search(low)
    if AHEAD_SAID.search(low) and not named_month:
        return ahead[:2]
    return gone[:2] if (today - gone[1]).days < (ahead[0] - today).days else ahead[:2]


def add_months(day: date, n: int) -> date:
    """The same day `n` months on, or that month's last day."""
    month = day.month - 1 + n
    year, month = day.year + month // 12, month % 12 + 1
    last = (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day.day, last))
