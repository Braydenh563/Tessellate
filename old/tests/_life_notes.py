"""Notes kept on given days, a question asked through chat, and what its answer claims: shared by the life times tests."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from tests._clock import pin_clock
from tessellate.core import deps
from tessellate.core.database import Entry

PINNED = datetime(2026, 12, 26, 20, 0, tzinfo=timezone.utc)
#: The ordinary days round the third of June, so a day said has something to be answered from.
ROUND = (("Quiet one. Soup and the crossword.", "2026-06-01", "Journal", None), ("Felt odd and tired. Worried about money.", "2026-06-04", "Journal", None),
         ("Sorted the shed out with the radio on.", "2026-06-09", "Journal", None))
#: Every way the answer has of saying a day, or a number of days, as a fact.
_CLAIM = re.compile(r"\]\(#/notes/\d+\) (?:was|were|is from) |were both |\*\*\d+ days?\b|the same day\*\*|the other way round", re.I)


def at(day: str | datetime) -> datetime:
    return day if isinstance(day, datetime) else datetime.fromisoformat(day if "T" in day else f"{day}T12:00")


def keep(client, monkeypatch, notes) -> list[int]:  # noqa: ANN001
    """`notes` as all the notebook holds, each (text, day written, category, day changed or None) and any columns besides."""
    pin_clock(monkeypatch, PINNED)
    ids = [client.post("/entries", json={"content": text, "category": shelf}).json()["id"] for text, _day, shelf, *_more in notes]
    with next(deps.get_session()) as session:
        for entry in session.query(Entry):
            entry.is_deleted = entry.id not in ids
        for i, (_text, day, _shelf, changed, *more) in zip(ids, notes, strict=True):
            entry = session.get(Entry, i)
            entry.created_at = at(day)
            entry.edited_at = at(changed or day)
            for name, value in (more[0] if more else {}).items():
                setattr(entry, name, value)
        session.commit()
    return ids


def chat(client, question: str, **body) -> str:  # noqa: ANN001
    said = client.post("/chat/stream", json={"question": question, **body}).text
    events = [json.loads(line) for line in said.splitlines() if line.startswith("{")]
    return "".join(str(e.get("delta") or "") for e in events if e.get("type") == "answer")


def claims(said: str) -> bool:
    return _CLAIM.search(said) is not None
