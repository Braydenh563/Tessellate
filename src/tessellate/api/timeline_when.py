"""The range a Timeline search says in words: "March 2026", "yesterday", "invoices last week".

Read by the search's one reader (`search/query.understand`), so the box here, Find and the Notes list agree on what
"last week" is. The Timeline has days to come as well, so a range ahead is kept ("dentist next week").
"""

from __future__ import annotations

import re
from datetime import timedelta

from tessellate.core.database import utcnow
from tessellate.search import query as search_query


def said(q: str, tz: int, locale: str) -> dict:
    """`{"when", "since", "until", "words"}`: the phrase, its first and last day (null: open), what is left to look for."""
    year = q.strip()
    if re.fullmatch(r"(19|20)\d\d", year):  # a year typed alone is that year (L-timeline-13100)
        return {"when": year, "since": f"{year}-01-01", "until": f"{year}-12-31", "words": ""}
    today = (utcnow() + timedelta(minutes=tz)).date()
    asked = search_query.understand(q, today, locale or None, ahead=True)
    if not asked.has_range:
        return {"when": "", "since": None, "until": None, "words": q.strip()}
    return {
        "when": asked.when_phrase or " ".join(search_query.date_operators(q)),
        "since": asked.since.isoformat() if asked.since else None,
        "until": asked.until.isoformat() if asked.until else None,
        "words": "" if asked.time_only else search_query.undated(q, asked),
    }
