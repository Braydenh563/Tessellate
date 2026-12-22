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
#: Raised 2026-12-21 (L-chat-980): 179 of 200.
#: Raised 2026-12-21 (L-chat-1906): 185 of 200; a note that holds only part of what a one-fact question asks is "not in your notes" (umbrella, electricity bill, plumber, tom's birthday, ...).
#: Raised 2026-12-22 (L-chat-1906): 186 of 200; "what does X cover" answers with the sentence that says it.
FLOORS = {"when": 30, "where": 23, "amount": 29, "who": 23, "yesno": 25, "compare": 13, "what": 15, "follow": 28}
TOTAL = 186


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
