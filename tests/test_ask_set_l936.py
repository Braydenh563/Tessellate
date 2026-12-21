"""L-chat-936: the 200-question set is the measure of the composer's reading.

One run of `tests/_ask_set.py` over a seeded notebook, model off, at a fixed
clock. A question is right when the wanted span leads the answer; a question no
note answers is right when the answer is one short line that quotes nothing.
The floors are what was measured when each slice landed: they only go up, and
a slice that raises a score raises its floor in the same commit.
"""

from __future__ import annotations

from tests import _ask_set
from tests._clock import pin_clock

#: Measured 2026-12-20 on the base of the row: 140 of 200.
#: Raised 2026-12-21 (L-chat-980): 186, the digest lead, superlatives in a note, "is A more than B".
#: Raised again 2026-12-21: 191, a possessive the notes never give, "how much will it cost", "for how long".
FLOORS = {"when": 30, "where": 21, "amount": 28, "who": 24, "yesno": 25, "compare": 15, "what": 18, "follow": 30}
TOTAL = 191


def _missed(rows: list[dict], kind: str | None = None) -> str:
    return "\n".join(f"{r['kind']}: {r['ask']} -> {_ask_set.lead(r['text'])[:120]}" for r in rows if not r["right"] and kind in (None, r["kind"]))


def test_the_set_holds_two_hundred_questions_of_every_kind():
    asked = _ask_set.questions()
    assert len(asked) == 200
    assert {row["kind"] for row in asked} == set(FLOORS)


def test_the_set_stays_at_or_above_its_floors(client, session, monkeypatch):
    # One run for every floor: the set takes half a minute, so it is asked once.
    pin_clock(monkeypatch, _ask_set.NOW)
    rows = _ask_set.run(client, session)
    good = sum(row["right"] for row in rows)
    assert good >= TOTAL, f"{good} of {len(rows)} right, floor {TOTAL}\n{_missed(rows)}"
    below = {kind: got for kind, (got, _) in _ask_set.scores(rows).items() if got < FLOORS[kind]}
    assert not below, f"below floor {below}\n" + "\n".join(_missed(rows, kind) for kind in below)
