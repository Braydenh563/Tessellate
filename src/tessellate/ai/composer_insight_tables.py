"""The insight lines (CHAT_PLAN Phase 6, decision 32): templates, hedges and slot types.

Each line a measurement with one fixed hedge, never a claim. Every slot is typed
(`INSIGHT_SLOTS`); `tests/test_insights.py` holds the slots to it. Split out of
`composer_tables` for its size cap; re-exported there."""

from __future__ import annotations

INSIGHT_TEMPLATES: dict[str, str] = {
    "recurrence": "{subject} has come up {count} times since {since}{after}; {hedge}.",
    "streak": "You have written about {subject} {weeks} weeks running.",
    "drift": "Since {since}, no later note picks up {plan}. It may still be open.",
    "contrast": "On {first} you wrote {before}; on {last}, {after_said}. You may have changed your mind.",
    "load": "The week of {week} had {count} notes against a usual {usual}; a busy week.",
    "time_of_day": "Of your {subject} notes, {count} of {total} say {when}.",
    "span": "You first wrote about {subject} on {first} and last on {last}, {count} notes in all.",
    "together": "Your notes about {subject} also name {other} in {count} of them.",
    "silence": "Nothing about {subject} since {last}.",
}
INSIGHT_HEDGES: dict[str, str] = {
    "hobby": "that may be a hobby forming",
    "recurs": "that keeps coming up",
}
#: What each slot may hold: "count" (a whole number the rule counted),
#: "date" (a day the notes were written), "subject" (the asked word or a tag),
#: "span" (a note's own words, a fact's text), "clause" (a fixed clause with a
#: count in it), "hedge" (one of `INSIGHT_HEDGES`).
INSIGHT_SLOTS: dict[str, str] = {
    "count": "count", "weeks": "count", "usual": "count",
    "since": "date", "first": "date", "last": "date", "week": "date",
    "subject": "subject", "plan": "span", "before": "span", "after_said": "span",
    "after": "clause", "hedge": "hedge", "total": "count", "other": "subject", "when": "word",
}
